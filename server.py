#!/usr/bin/env python3
"""PR Flash — realtime PR review streamed from Fireworks Nexus Ultra-fast."""
import json, os, time, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE_URL = os.environ.get("FIREWORKS_BASE_URL", "https://api.fireworks.ai/inference/v1")
API_KEY = os.environ.get("FIREWORKS_API_KEY", "")
MODEL = os.environ.get("FIREWORKS_MODEL", "accounts/fireworks/models/nexus-auto")
HERE = os.path.dirname(os.path.abspath(__file__))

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
    """Yield (text_chunk, tokens_so_far, elapsed) from the Nexus SSE stream."""
    payload = {"model": model, "stream": True, "max_tokens": 2000,
               "messages": [{"role": "user", "content": PROMPT + diff}]}
    req = urllib.request.Request(
        BASE_URL + "/chat/completions", data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {API_KEY}"})
    t0 = time.time(); tokens = 0
    with urllib.request.urlopen(req, timeout=120) as r:
        for raw in r:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:") or line == "data: [DONE]":
                continue
            try:
                delta = json.loads(line[5:])["choices"][0]["delta"].get("content", "")
            except Exception:
                continue
            if delta:
                tokens += 1
                yield delta, tokens, time.time() - t0

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        with open(os.path.join(HERE, "index.html"), "rb") as f:
            body = f.read()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path != "/review":
            self.send_response(404); self.end_headers(); return
        data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        diff = data.get("diff") or fetch_diff(data["pr_url"])
        model = data.get("model") or MODEL
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        try:
            for chunk, tokens, elapsed in stream_review(diff, model):
                event = {"text": chunk, "tokens": tokens,
                         "tok_s": round(tokens / elapsed) if elapsed else 0,
                         "elapsed_ms": int(elapsed * 1000)}
                self.wfile.write(f"data: {json.dumps(event)}\n\n".encode())
                self.wfile.flush()
        except Exception as e:
            self.wfile.write(f"data: {json.dumps({'error': str(e)})}\n\n".encode())
        self.wfile.write(b"data: [DONE]\n\n")

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8790"))
    print(f"PR Flash on :{port}, model={MODEL}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
