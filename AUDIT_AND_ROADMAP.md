# SILENT V2 — Code Audit and Modular Roadmap

Audit basis: the supplied `SILENT-V2-Combined-Windows` source archive. This is a source-level audit; it is not a claim that Windows audio, live Gemini traffic, Excel COM, camera, or the packaged installer were exercised in this Linux runtime.

## Existing architecture

- `main.py`: Gemini Live session, microphone/playback loops, reconnection handling, inline tool dispatch, monitor scheduling, and session lifecycle. This remains the largest refactor target.
- `ui.py`: PyQt6 HUD, controls, file drop zone, settings, audio status, and UI callbacks. Keep UI work on the Qt thread and long-running work off it.
- `core/gemini.py`: Gemini API model tiers, quota/model fallback, one-shot requests, and live-model selection.
- `core/action_loader.py` + `actions/*.py`: discovers tools from their `TOOL` declarations; this is the preferred extension pattern.
- `core/silent_bridge.py` + `silent_v2_all_in_one.py`: task/policy/resource foundation and audit trail.
- `core/confirm.py`: UI-owned confirmation token; model-supplied flags cannot grant approval.
- `memory/`: API configuration, session memory, and user preferences.
- `dashboard/`: FastAPI remote-control dashboard.
- `plugins/`: optional feature adapters.

## Confirmed source issues fixed in this increment

1. The network retry message always suggested a VPN, without evidence. Added `core/network_diagnostics.py`; messages now distinguish common DNS, timeout, TLS, API-key, quota, and permission errors and never assume VPN is required.
2. Failed Gemini reconnects were displayed as `SLEEPING`, even when the user had not requested sleep. The HUD/dashboard now use `CONNECTING` while reconnecting.
3. Wake-word mode could auto-sleep after two minutes. Inactivity sleep is disabled by default; the timeout check is configurable and manual sleep/mute controls remain.
4. CSV reading passed `errors=` to `pandas.read_csv`, which is not the supported argument. It now uses `encoding_errors=`.
5. `pandas` was described as optional even though CSV/Excel analysis depends on it. It is now included in `requirements.txt`.
6. File-level Excel support had no deterministic cell-fill operation. Added `.xlsx` fill/update that validates worksheet/cell addresses, writes a separate `*_filled.xlsx` file, and reopens the saved file to verify it.
7. The action policy now requires confirmation for destructive deletes, system power, OS package-manager installs, and GitHub publishing. Complete explicit one-to-one message/email requests and normal Python coding installs run without a second generic prompt.
8. The shutdown tool was named `shutdown_jarvis` despite the product name being SILENT V2. Renamed the exposed tool to `shutdown_silent` and updated the identity prompt/dashboard labels.
9. Added `actions/ai_studio.py` as a modular hand-off to official Gemini/ChatGPT/Claude websites. It copies the model-prepared prompt and opens the website, but deliberately does not press Send or upload private files automatically.

## Important current limitations

- `main.py` and `ui.py` are still large modules. This increment adds focused modules but does not claim the entire application has been fully decomposed.
- Excel fill works on `.xlsx` files. It does not yet drive an already-open Excel window or guarantee that every workbook formula, macro, pivot table, or external link remains semantically unchanged. The source workbook is preserved.
- Consent-based speaker profiles and WAV-file matching are now implemented as optional modules, but live microphone matching and automatic per-speaker voice switching are not integrated. A person's gender must not be inferred from voice or appearance; each known speaker should explicitly choose a voice.
- Optional text-based emotion cues are implemented conservatively; they are not a reliable emotion detector and should never be treated as diagnosis or ground truth.
- The AI website hand-off opens a browser and copies the prompt only. Website automation is fragile and should not auto-submit content or upload files without a clear user action.
- A direct Gemini image-generation action is included, but its API response format, model access, and quota need live validation with the user's key.
- The `CONNECTING` state change and all audio/network behavior need a Windows end-to-end run.

## Recommended phases

1. **Stabilization** — run installer/tests on Windows; capture the exact exception class for the connection failure; validate API key/model access and mic device diagnostics.
2. **Core modularization** — split `main.py` into `core/session_manager.py`, `core/audio_pipeline.py`, `core/lifecycle.py`, and `core/tool_dispatch.py` behind stable interfaces; split `ui.py` only after regression tests exist.
3. **Excel/Office** — test file-backed Excel fill/analyze; add optional Windows Excel COM adapter for already-open workbooks with process cleanup and approval on overwrites.
4. **Voice and identity** — add explicit speaker enrollment, local match threshold, unknown-speaker name prompt, per-speaker voice preference, manual override, camera verification only with opt-in, and tests for false matches. Do not infer gender.
5. **AI integrations and image studio** — add a provider registry (Gemini API plus explicitly user-selected logged-in web apps), image-capable Gemini API workflow, prompt history, image gallery, and consent before external uploads.
6. **Windows automation and GitHub** — UI Automation adapters, GitHub OAuth/token storage in Windows Credential Manager, safe branch/commit/PR flows, diff preview and confirmation before pushing.
7. **Packaging and hardening** — regression suite, secrets audit, performance measurements, reproducible PyInstaller/installer build, and Windows 10/11 acceptance test.

## Acceptance tests run in this source workspace

- `python -m compileall -q .` — passed.
- `python test_terminal_action.py` — passed.
- `python silent_v2_integration_test.py` — passed after updating expected risk policy.
- `python test_silent_fixes.py` — passed for network diagnostics, Excel cell fill/verification/source preservation, and permission risk classifications.

Not tested here: live Gemini API requests, actual Windows microphone/speaker behavior, Excel COM automation, camera-based verification, external website interaction, and Windows installer execution.

## Expanded modules added in the next stabilization pass

- `core/safe_edit.py`: atomic text writes and timestamped backups for existing code files; code helper and project builder now use it.
- `actions/app_typing.py`: direct clipboard-first typing into the focused application, without a repeated SILENT confirmation. The target window must be focused.
- `actions/excel_live.py`: optional Windows Excel COM adapter for list/read/write against the active or specified workbook. Not live-tested here.
- `actions/email_sender.py`: Gmail API send with one-time OAuth consent; requires user-supplied Google OAuth Desktop client JSON.
- `actions/github_tools.py`: local Git status/diff/log/commit and GitHub issues/PR operations. Push and PR creation are confirmation-gated; credentials are read from environment/local ignored config.
- `actions/image_studio.py`: direct Gemini image-generation request with optional prompt improvement and local output saving. Requires a supported image model, API access, and quota.
- `actions/speaker_manager.py` + `core/speaker_profiles.py`: consent-based WAV enrollment/matching using optional `resemblyzer`, local profiles, and explicitly selected voice preference. Live mic recognition and automatic voice switching are not integrated yet.
- `actions/camera_check.py` + `core/camera_verification.py`: explicit-consent face-presence check only, not identity verification.
- `actions/emotion_cues.py` + `core/emotion_cues.py`: optional weak text cues; not a reliable emotion detector.
- `core/silent_bridge.py`: complete explicit single-recipient message/email requests and Python package installs no longer trigger a generic second confirmation; ambiguous requests are not guessed. File deletion, system power, OS package-manager installation, GitHub push and PR publishing remain guarded.
- `TEST_WINDOWS.bat` includes `test_silent_fixes.py` so the new offline regression suite runs on Windows.

## Honest completion boundary

This is a broader modular implementation, not a claim that every requested feature is fully autonomous. Speaker profiles are available for recorded WAV files but are not yet connected to each live microphone turn; per-speaker automatic voice switching is therefore not active. Camera support only detects face presence, not identity. Emotion cues are weak language signals. Website hand-off copies prompts but does not auto-submit them. Windows COM, microphone, camera, Gmail OAuth, GitHub network calls, and Gemini image generation require live tests on the target machine. The app cannot bypass Windows UAC or permissions imposed by a third-party application.
