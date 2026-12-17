# PR Flash ⚡ — submission draft (Fireworks Ultra-fast Buildathon, Indie)

Deadline: Mon 2026-12-21 14:59 Hanoi. Showcase + submission form Fri 2026-12-18.
Repo: https://github.com/hataiit9x/pr-flash

## What it does

PR Flash turns code review into a realtime experience. Paste a GitHub PR link
or a raw diff and a severity-tagged review (🔴 bug/security, 🟡 risk, 🔵 style,
each with file:line and a one-line fix) streams back token-by-token with a live
tok/s meter, token count, elapsed timer and time-to-first-token. Race mode runs
the same diff on two models in parallel panes with a winner badge — inference
speed stops being a spec-sheet number and becomes something you watch.

## How Nexus / Fireworks fits

The whole product is built around Ultra-fast inference: long prompt (the diff),
long answer (the review), and a user staring at the screen. That is exactly
where Nexus Ultra-fast wins. The server speaks the OpenAI-compatible
`/chat/completions` SSE protocol, so the Nexus endpoint drops in via env vars
(`FIREWORKS_API_KEY`, `FIREWORKS_BASE_URL`, `FIREWORKS_MODEL=nexus-auto`) with
zero code change. During the build week the app runs on an interim
OpenAI-compatible backend (Nebius Token Factory fast models) because the Nexus
Pass redemption required a payment step; the swap to Nexus is configuration,
not a rewrite. Race mode is designed for the headline demo: Nexus Ultra-fast
vs a standard model on the identical diff.

Measured on the interim backend (2026-12-17, small diff with planted SQLi):
DeepSeek-V4.1-Flash-fast streamed at ~270–320 tok/s end-to-end (real usage
tokens), Qwen3-30B-A3B at ~35–41 tok/s, both panes completing in ~3.5s wall
in race mode. The meter is computed from actual stream usage — no fake numbers.

## Demo steps

1. Open the app, paste a real GitHub PR URL, hit Review ⚡ — findings stream in.
2. Toggle 🏁 Race mode, run again — two panes, timers, winner badge.
3. Paste a diff with a planted SQL injection — 🔴 finding, file:line, fix.
4. Close on the meter: TTFT + tok/s is why review becomes interactive.

## Tech

Python stdlib server (no dependencies), single-page vanilla JS UI, SSE relay
with per-token tok/s events and final usage correction. Diff fetching via
GitHub `.diff`, 120k char cap, graceful errors for bad URLs/empty input.

## Remaining before submit

- [ ] Redeem Nexus Pass / get Fireworks key → set `FIREWORKS_*` env, re-measure
- [x] Record demo video (race mode is the money shot) — `demo/pr-flash-demo.mp4`, 85s
- [ ] Public live link for judges (deploy or tunnel)
- [ ] Fill HackerSquad submission form when it opens Fri 2026-12-18
