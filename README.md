# PR Flash ⚡

Paste a PR link or a diff. Get a full code review streamed back in seconds,
powered by Fireworks Nexus Ultra-fast inference.

Built for the Fireworks Ultra-fast Buildathon (Dec 14–20, 2026), Indie track.

## The idea

Code review is where LLM latency hurts most: a 2,000-line diff means a long
prompt and a long answer. PR Flash makes the wait disappear:

- Paste a GitHub PR URL or raw diff
- Review streams token-by-token at Ultra-fast speed, with a live tok/s meter
- Side-by-side race mode: same diff, Ultra-fast model vs a standard model,
  timers running — the speed difference is the demo

## Architecture

```
Browser (single-page UI)
  │  POST /review {pr_url | diff}
  ▼
Server (Python stdlib)
  ├─ fetch PR diff from GitHub (public API, .diff endpoint)
  ├─ build review prompt (bugs, security, style, tests — severity-tagged)
  └─ stream completion from Fireworks Nexus (OpenAI-compatible SSE)
        └─ relay tokens + live tok/s to the browser
```

- `server.py` — HTTP server, diff fetching, streaming relay
- `index.html` — paste box, streaming review pane, race mode, tok/s meter

## Configuration

| Env var | Value |
|---|---|
| `FIREWORKS_API_KEY` | Fireworks / Nexus API key |
| `FIREWORKS_BASE_URL` | Nexus OpenAI-compatible base URL (from promo activation) |
| `FIREWORKS_MODEL` | Ultra-fast model id (Nexus Auto) |
| `PORT` | `8790` |

Run: `python3 server.py`, then open http://127.0.0.1:8790
