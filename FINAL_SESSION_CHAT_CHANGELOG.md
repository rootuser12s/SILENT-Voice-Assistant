# SILENT V2 Professional — Session Chat & Dashboard Update

## Implemented
- Expanded the default dashboard window to 1280×800 (minimum 1024×650) so the reference-style layout has room for the brain and conversation panel.
- Added a live conversation panel below the animated brain with a text entry box, Send button, and Enter-to-send. It routes through the same existing text-command callback as the original UI.
- Routed system/user/assistant log events into the visible chat panel with bounded scrollback; this panel starts empty on each app launch.
- Added lightweight process CPU/RAM display using the already-installed `psutil` library, without spawning subprocesses on the metric timer.
- Updated connection/state labels so connecting, listening, speaking, sleeping and muted states are visible instead of always showing Online.
- Kept the brain artwork, binary rain, neural sparks, mic button, waveform, settings shortcuts, low-CPU animation cadence, 40 ms audio chunking and bounded playback queue.
- Improved the runtime prompt to answer new turns promptly, avoid repeating the previous answer, and speak in the user's language/script.
- Session summaries now preserve decisions, completed actions and unresolved next steps; the latest five compact summaries are included in future prompts. The visible conversation starts fresh after restart.
- Changed `TEST_WINDOWS.bat` so it runs automated tests rather than launching the assistant as a test step.
- Changed `RUN_WINDOWS.bat` so an app exit always leaves a console open and saves output to `logs\startup.log` for diagnosis.
- Added `PHONE_NOTIFICATIONS_SETUP.md` documenting current phone support boundaries and a safe path for a future Android notification bridge.

## Important limitations
- The latest Windows GUI, microphone, speaker and Gemini Live session could not be interactively tested in this Linux build environment because PyQt6 is not installed here. Windows hardware/runtime verification is still required.
- The QR-based Connect Phone feature is remote control/interaction, not a verified Android call/SMS notification listener. Automatic call/SMS detection and read-aloud are **not claimed as working** in this build; that needs a permission-based Android companion `NotificationListenerService` and secure bridge.
- The requested “1 GB memory” is not used as a live AI context window. The app keeps a fresh visible chat after restart and stores compact session summaries for continuity; sending gigabytes of transcript into a model would be impractical and slow.
- No API keys, `.env`, personal long-term memory, or runtime audit logs are bundled.
