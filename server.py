#!/usr/bin/env python3
"""PR Flash — realtime PR review, streamed token-by-token with a live tok/s meter.

Backend is any OpenAI-compatible endpoint. Switching providers is env-only:

  Fireworks Nexus : FIREWORKS_API_KEY / FIREWORKS_BASE_URL / FIREWORKS_MODEL
  Nebius (interim): NEBIUS_API_KEY    / NEBIUS_BASE_URL    / NEBIUS_MODEL_ID

If neither key is set and the Muse connector surrogate helper is available
(local dev on the Muse VM), requests go through the custom.nebius connector
so no key ever touches disk. Keys are never hardcoded or logged.
"""
import json, os, sys, time, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))

# --- backend selection -------------------------------------------------------
if os.environ.get("FIREWORKS_API_KEY"):
    BACKEND = "fireworks-nexus"
    BASE_URL = os.environ.get("FIREWORKS_BASE_URL", "https://api.fireworks.ai/inference/v1")
    API_KEY = os.environ["FIREWORKS_API_KEY"]
    DEFAULT_MODEL = os.environ.get("FIREWORKS_MODEL", "accounts/fireworks/models/nexus-auto")
    MODELS = [DEFAULT_MODEL,
              os.environ.get("FIREWORKS_MODEL_ALT", "accounts/fireworks/models/deepseek-v3p1")]
elif os.environ.get("NEBIUS_API_KEY"):
    BACKEND = "nebius"
    BASE_URL = os.environ.get("NEBIUS_BASE_URL", "https://api.tokenfactory.nebius.com/v1")
    API_KEY = os.environ["NEBIUS_API_KEY"]
    DEFAULT_MODEL = os.environ.get("NEBIUS_MODEL_ID", "deepseek-ai/DeepSeek-V4.1-Flash-1017-fast")
    MODELS = [DEFAULT_MODEL, "Qwen/Qwen3-30B-A3B-Instruct-2507"]
else:
    # Local Muse VM: inject the Nebius key per-request via connector surrogate.
    BACKEND = "nebius-surrogate"
    BASE_URL = os.environ.get("NEBIUS_BASE_URL", "https://api.tokenfactory.nebius.com/v1")
    API_KEY = None
    DEFAULT_MODEL = os.environ.get("NEBIUS_MODEL_ID", "deepseek-ai/DeepSeek-V4.1-Flash-1017-fast")
    MODELS = [DEFAULT_MODEL, "Qwen/Qwen3-30B-A3B-Instruct-2507"]
    sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
    from dynamic_credentials import add_surrogate_to_request  # noqa: E402

PROMPT = """You are a senior code reviewer. Review this diff.
Report only real issues, grouped by severity: 🔴 bug/security, 🟡 risk, 🔵 style.
Each finding: file:line, one-line problem, one-line fix. End with a one-line verdict.
Be terse. No praise, no restating the diff.

DIFF:
"""


def fetch_diff(pr_url):
    url = pr_url.rstrip("/") + ".diff"
    req = urllib.request.Request(url, headers={"User-Agent": "pr-flash"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")[:120_000]


def stream_review(diff, model):
    """Yield (text, tokens_so_far, elapsed_s, usage_or_None) from the SSE stream."""
    payload = {"model": model, "stream": True, "max_tokens": 2000,
               "stream_options": {"include_usage": True},
               "messages": [{"role": "user", "content": PROMPT + diff}]}
    if BACKEND.startswith("nebius"):
        payload["reasoning_effort"] = "low"  # keep TTFT low; review needs speed
    headers = {"Content-Type": "application/json"}
    if API_KEY:
        headers["Authorization"] = f"Bearer {API_KEY}"
    req = urllib.request.Request(BASE_URL + "/chat/completions",
                                 data=json.dumps(payload).encode(), headers=headers)
    if API_KEY is None:
        add_surrogate_to_request(req, "custom.nebius",
                                 allowed_hosts=["api.tokenfactory.nebius.com"])
    t0 = time.time()
    tokens = 0
    first = None
    with urllib.request.urlopen(req, timeout=180) as r:
        for raw in r:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:") or line == "data: [DONE]":
                continue
            try:
                obj = json.loads(line[5:])
            except Exception:
                continue
            usage = obj.get("usage")
            delta = ""
            if obj.get("choices"):
                delta = obj["choices"][0].get("delta", {}).get("content", "") or ""
            if delta:
                if first is None:
                    first = time.time()
                tokens += 1
                yield delta, tokens, time.time() - t0, None
            if usage:
                real = usage.get("completion_tokens", tokens)
                yield "", real, time.time() - t0, {
                    "completion_tokens": real,
                    "prompt_tokens": usage.get("prompt_tokens"),
                    "ttft_ms": int((first - t0) * 1000) if first else None,
                }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/healthz", "/health"):
            return self._json({"ok": True, "backend": BACKEND,
                               "model": DEFAULT_MODEL, "models": MODELS})
        if self.path == "/models":
            return self._json({"backend": BACKEND, "models": MODELS,
                               "default": DEFAULT_MODEL})
        with open(os.path.join(HERE, "index.html"), "rb") as f:
            body = f.read()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path != "/review":
            return self._json({"error": "not found"}, 404)
        try:
            data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            diff = (data.get("diff") or "").strip()
            if not diff and data.get("pr_url"):
                diff = fetch_diff(data["pr_url"].strip())
            if not diff:
                return self._json({"error": "paste a diff or a GitHub PR URL"}, 400)
        except Exception as e:
            return self._json({"error": f"could not load diff: {e}"}, 400)
        model = data.get("model") or DEFAULT_MODEL
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        try:
            for chunk, tokens, elapsed, usage in stream_review(diff, model):
                event = {"text": chunk, "tokens": tokens, "model": model,
                         "tok_s": round(tokens / elapsed) if elapsed > 0 else 0,
                         "elapsed_ms": int(elapsed * 1000)}
                if usage:
                    event["usage"] = usage
                    event["done"] = True
                self.wfile.write(f"data: {json.dumps(event)}\n\n".encode())
                self.wfile.flush()
        except Exception as e:
            try:
                self.wfile.write(f"data: {json.dumps({'error': str(e)})}\n\n".encode())
            except Exception:
                pass
        try:
            self.wfile.write(b"data: [DONE]\n\n")
        except Exception:
            pass


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8790"))
    print(f"PR Flash on :{port} backend={BACKEND} model={DEFAULT_MODEL}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
