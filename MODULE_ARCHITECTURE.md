# SILENT V2 module map

## Runtime and dispatch

- `main.py` — Gemini Live connection, audio send/receive, tool dispatch and lifecycle (legacy large module; future safe split target).
- `ui.py` — PyQt desktop HUD, controls, audio level and confirmation banner.
- `core/action_loader.py` — discovers `actions/*.py` modules that expose a `TOOL` dictionary.
- `core/silent_bridge.py` — task/policy/resource/audit wrapper for each registered action.
- `silent_v2_all_in_one.py` — task state machine, risk levels, resource manager and policy foundation.

## Core services

- `core/gemini.py` — Gemini-only model routing, timeouts and fallback tiers.
- `core/network_diagnostics.py` — actionable connection error classification.
- `core/safe_edit.py` — atomic local writes and external timestamped backups.
- `core/speaker_profiles.py` — opt-in local speaker embedding profiles and explicit voice preferences.
- `core/camera_verification.py` — opt-in face-presence check (not identity verification).
- `core/emotion_cues.py` — weak, optional text-language cues; not ground truth.
- `memory/` — settings, session/long-term memory and user preferences.

## Action modules added/expanded

- `actions/code_helper.py`, `actions/dev_agent.py` — single-file and multi-file coding, now using safe backups.
- `actions/file_processor.py` — local document processing and verified `.xlsx` copies.
- `actions/excel_live.py` — Windows Excel COM operations against the active/specified workbook.
- `actions/app_typing.py` — clipboard-first typing into the focused desktop app.
- `actions/send_message.py`, `actions/email_sender.py` — explicitly requested messages and Gmail API sending.
- `actions/ai_studio.py`, `actions/image_studio.py` — AI website hand-off and direct Gemini image generation.
- `actions/github_tools.py` — Git status/diff/log/commit and GitHub issues/PRs/push.
- `actions/speaker_manager.py`, `actions/camera_check.py`, `actions/emotion_cues.py` — optional privacy-conscious profile/camera/cue helpers.

## Add a new action

1. Create `actions/feature_name.py`.
2. Implement `feature_name(parameters: dict, player=None) -> str`.
3. Export a module-level `TOOL` dict with `name`, `description`, `parameters`, and `handler`.
4. Run `python -m compileall -q .`, `python test_silent_fixes.py`, and `python silent_v2_integration_test.py`.
5. Add an offline regression test for both success and failure. Do not report a task complete unless the handler's result verifies it.

## Permission policy

Routine local actions and explicitly specified one-to-one communications do not show a second generic confirmation. Destructive deletes, system power, OS package-manager installs, GitHub push and PR publishing retain confirmation. This does not bypass Windows UAC, app-specific consent, Gmail OAuth consent, or the need to keep API tokens private.
