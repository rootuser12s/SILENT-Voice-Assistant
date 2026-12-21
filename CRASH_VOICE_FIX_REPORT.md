# SILENT V2 — Startup Crash and Voice Backlog Fix

## Changes
- Fixed a startup/runtime crash in `ui.py`: `_BrainVisual._tick()` incremented `self._rotation`, but `_BrainVisual.__init__()` did not initialize that attribute. The first animation timer tick could raise `AttributeError` and stop the dashboard animation / destabilize the UI. `_rotation = 0.0` is now initialized before the timer starts.
- Changed the Live audio queue overflow policy. Previously, when the bounded queue filled, the newest 40 ms slices were discarded, which could cause missing pieces and audible gaps later in a spoken response. It now evicts one oldest slice and queues the current slice, keeping the Live receive loop non-blocking and favoring current speech over stale backlog. A rate-limited log records overflow.
- Updated the assistant prompt to allow brief, mild playful swearing / witty roasts when a user is clearly casually insulting SILENT, while avoiding slurs, threats, sexual harassment, degrading abuse, and escalation during serious/distressed situations.
- Added `test_startup_audio_banter_regression.py` for the rotation initialization, queue overflow policy, and conversational tone policy.

## Verification
- `python -m compileall -q main.py ui.py core memory actions dashboard test_startup_audio_banter_regression.py` — passed.
- Every `test_*.py` script — passed in this environment.
- `silent_v2_integration_test.py` — passed.
- ZIP integrity test — run after packaging.

## Important limits
- The GUI and audio hardware were not interactively exercised on the user's Windows PC from this environment. The rotation initialization bug is directly identified and fixed, but the reported crash should be confirmed on the target PC.
- Audio queue overflow handling can reduce gaps caused by stale-queue overflow; it cannot eliminate network jitter, Gemini service latency, driver problems, or device underruns. If stutter continues, send `logs/startup.log` and `AUDIO:` messages from the app.
- No API keys or `.env` secrets are bundled.
