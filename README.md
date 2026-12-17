# PR Flash ⚡

Paste a PR link or a diff. Get a full code review streamed back in seconds,
with a live tok/s meter — and race two models side by side on the same diff.

Built for the Fireworks Ultra-fast Buildathon (Dec 14–20, 2026), Indie track, solo.

## The idea

Code review is where LLM latency hurts most: a 2,000-line diff means a long
prompt and a long answer. PR Flash makes the wait disappear:

- Paste a GitHub PR URL or raw diff
- Review streams token-by-token, severity-tagged (🔴 bug/security, 🟡 risk, 🔵 style)
- Live meter: tok/s, token count, elapsed, time-to-first-token — computed from
  real stream usage, never faked
- 🏁 Race mode: same diff, two models in parallel panes, timers running,
  winner badge on the faster finish — the speed difference is the demo

## Architecture

```
Browser (single-page UI, no build step)
  │  POST /review {pr_url | diff, model}   (one call per race pane)
  ▼
Server (Python stdlib only, ThreadingHTTPServer)
  ├─ fetch PR diff from GitHub (.diff endpoint)
  ├─ build review prompt (severity-tagged, terse, file:line + fix)
  └─ stream completion from an OpenAI-compatible endpoint (SSE)
        └─ relay tokens + live tok/s + final usage to the browser
```

- `server.py` — HTTP server, diff fetching, streaming relay, `/healthz`, `/models`
- `index.html` — paste box, model pickers, race mode, tok/s meters

## Configuration (env-only provider switch)

| Env var | Value |
|---|---|
| `FIREWORKS_API_KEY` | Fireworks / Nexus API key (takes precedence) |
| `FIREWORKS_BASE_URL` | Nexus OpenAI-compatible base URL (default `https://api.fireworks.ai/inference/v1`) |
| `FIREWORKS_MODEL` | Ultra-fast model id (default `accounts/fireworks/models/nexus-auto`) |
| `FIREWORKS_MODEL_ALT` | Race-mode opponent model id |
| `NEBIUS_API_KEY` | Nebius Token Factory key (interim backend) |
| `NEBIUS_BASE_URL` | Default `https://api.tokenfactory.nebius.com/v1` |
| `NEBIUS_MODEL_ID` | Default `deepseek-ai/DeepSeek-V4.1-Flash-1017-fast` |
| `PORT` | `8790` |

The backend is any OpenAI-compatible `/chat/completions` SSE endpoint, so
moving from the interim Nebius backend to Fireworks Nexus Ultra-fast is just
setting the `FIREWORKS_*` variables — no code change. Keys are read from the
environment only, never hardcoded or logged.

Run:

```bash
FIREWORKS_API_KEY=... python3 server.py   # or NEBIUS_API_KEY=...
# open http://127.0.0.1:8790
```

## Demo script (60 seconds)

1. Paste a real PR URL → review streams in, meter climbing past 250 tok/s.
2. Toggle 🏁 Race mode → same diff on both models, winner badge lands.
3. Paste a diff with a planted SQL injection → 🔴 finding with file:line + fix.
4. Point at TTFT + tok/s: this is why Ultra-fast inference changes code review
   from "batch job" to "keystroke".
