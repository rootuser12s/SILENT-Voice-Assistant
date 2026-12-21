# SILENT V2 — Reference GUI Rotation Update

## Changes in this update
- Added a continuous lightweight pseudo-3D yaw rotation to the existing detailed brain artwork. It compresses horizontally at side-on angles and mirrors on the far half of the orbit.
- Increased neural spark count and concentrated spark positions over the brain area so the effect reads as brain activity rather than random panel noise.
- Kept binary rain, orbit rings, microphone-reactive intensity, waveform, system status, chat panel, phone pairing status, settings, and existing backend wiring.
- Enlarged the microphone button and improved its cyan radial glow.
- Updated the GUI regression test to assert that rotation and the revised neural animation remain present.

## Verification performed
- `python -m compileall -q main.py ui.py memory/config_manager.py` — passed.
- All test scripts (`test_*.py` and `silent_v2_integration_test.py`) — passed in this environment.
- ZIP integrity test — performed after packaging.

## Limitations
- PyQt6 is not installed in the build environment, so the GUI could not be launched interactively here. Actual rendering, Windows GPU/CPU use, microphone input, and audio playback must still be verified on the target PC.
- This update changes the GUI animation and microphone button styling; it does not claim to have fixed the reported voice stutter. Existing audio code uses 40 ms upstream chunks, a one-time <=25 ms startup priming window, and <=80 ms playback writes. To diagnose ongoing stutter, collect `logs/startup.log` and note whether it coincides with `AUDIO: Playback underrun` messages.
- Phone calls/SMS access still depends on a supported phone integration and user permissions; the dashboard does not fabricate phone data.
- No API keys or `.env` secrets are included.
