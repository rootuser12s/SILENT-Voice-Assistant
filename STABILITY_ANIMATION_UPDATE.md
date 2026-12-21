# SILENT V2 — Stability and Neural Animation Update

## Changes in this update

- Typed-command submission now observes the async send future. A stale/disconnected session or send timeout is logged as an explicit error rather than leaving the chat in `SENDING…` without explanation.
- Tool execution has a 120-second outer timeout guard. A failed or timed-out tool returns an explicit function response so the Live turn is not left waiting silently for a missing tool result. A timeout does not claim the action succeeded.
- Gemini Live `GoAway` messages now trigger proactive session renewal using the latest resumable handle.
- The neural HUD uses 720 animated nodes, dense binary rain (8-pixel columns and longer trails), and 512 seeded lightning paths rotated through bounded batches per frame, plus orbital electric arcs. The bounded batch is deliberate: drawing all effects at full intensity on every frame could starve the audio and command loops on integrated graphics.
- Existing project tools and safety gates are retained.

## Validation

- Python compilation passed for `main.py`, `ui.py`, `core/*.py`, and `actions/*.py`.
- All 12 `test_*.py` scripts passed in this environment.
- ZIP integrity check passed after packaging.
- Static tests cover typed-send diagnostics, tool timeout/reply safety, session GoAway handling, and dense bounded HUD effects.

## Not verified in this environment

- PyQt6 is not installed in the build container, so the actual desktop GUI could not be launched or visually benchmarked here.
- The target Windows PC's microphone, speaker device, Gemini credentials/network, browser login/profile, and long-running session have not been hardware-tested here.
- A tool timeout is a guardrail, not a guarantee that every third-party website or desktop action can always complete. If a timed-out operation has already started in an executor thread, the underlying OS/browser operation may continue; check the target app before retrying actions that could duplicate side effects.
