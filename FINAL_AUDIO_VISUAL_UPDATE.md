# SILENT V2 — Audio completeness and neural HUD update

## Changes in this package

- Playback no longer deliberately evicts/drops old 40 ms PCM slices when its output queue fills. The output queue is per-session and unbounded so the receive loop can continue processing Live messages and preserve generated speech. PCM at 24 kHz, signed 16-bit mono is approximately 2.88 MB per minute before Python object overhead; long sessions can use more memory if the audio device is slower than generation.
- Gemini Live `server_content.interrupted` now clears queued playback, resets visemes and the playback cursor, and stops speaking state so the assistant doesn't keep playing stale audio over an interruption.
- Prompt guidance asks for natural steady speech, complete read-alouds, no silent omission/summarization, and coherent 60–90-word sections for long readings. This guides model behavior but cannot guarantee the model never omits words.
- Neural HUD now has 220 bounded spark particles, denser binary-rain columns with longer trails, five under-brain rings, four side orbital ellipses, and four deterministic lightweight lightning strokes. Effects run on the existing Qt timer; no worker thread or GPU dependency was added for effects.

## Verification

Passed Python compileall and 13 automated test scripts: brain/empathy/audio, silent fixes, personalization/files, terminal safety, integration, action discovery, voice commands, hybrid dashboard, professional dashboard GUI, session memory, final dashboard, startup/audio banter, and lossless audio regression. Archive was re-extracted and tests were rerun after packaging.

## Important limits

- This environment does not have PyQt6 installed, so the actual Windows GUI could not be launched and visually inspected here.
- No physical Windows microphone/speaker or live Gemini session is available here. Audio changes are code-level fixes with regression coverage; real-device stutter still needs a Windows test.
- The brain uses a 2D source image with pseudo-3D perspective/orbit rendering, not a fully rigged 3D brain mesh. The lightning and particles are visual effects, not a simulation of real neural activity.
- The API key is not bundled. Configure it after installing the app.

## Research used

Official Google Gemini Live docs say audio output arrives in chunks; clients should preserve the stream, clear playback buffers on `interrupted`, use 20–40 ms streaming chunks, and handle generation/turn completion signals. For extended spoken responses, Google notes cadence may accelerate on long uninterrupted turns and recommends splitting output into sections under 100 words or under 50 seconds.

- https://ai.google.dev/gemini-api/docs/live-api/best-practices
- https://ai.google.dev/gemini-api/docs/live-api/capabilities
- https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/live-api/troubleshooting

## Windows setup

1. Extract the ZIP into a new folder.
2. Open that folder in File Explorer.
3. Double-click `INSTALL_WINDOWS.bat` and wait for it to finish.
4. Double-click `TEST_WINDOWS.bat`.
5. Double-click `RUN_WINDOWS.bat`.

If the app exits, send `logs\startup.log` with API keys and private data removed. Keep the previous working folder until the new one is confirmed working.
