# SILENT V2 — ENGINEERING REPAIR & PACKAGING PLAN (`REPAIR_PLAN.md`)

## Phase 1 — Audit & Backup (Completed)
- Created full pre-edit backup at `backups/SILENT-V2-Pre-Phase2-GUI-Repair-Backup.zip`.
- Documented exact root causes of the black center rectangle (`center_stage` in `HybridBrainDashboard` + cascading `background: #00060a` stylesheet) and overlapping controls.

## Phase 2 — Complete GUI Repair (`ui.py`, `core/offscreen_renderer.py`, `assets/hologram_backdrop.webp`)
1. Host all legacy compatibility cards and `center_stage` inside a hidden container (`self._legacy_container.hide()`) so no layout manager or child `QWidget` ever paints over the center of `HybridBrainDashboard`.
2. Scope `MainWindow`'s central widget stylesheet (`QWidget#SilentCentralWidget { background: #00060a; }`) so child widgets never inherit an unintended opaque black fill.
3. Clean static baked-in sample text inside the interactive widget slots of `assets/hologram_backdrop.webp` (chat history interior below `Hello Salman...`, chat input interior, top-right provider/model combo interiors, and voice options combo/slider interior).
4. Align all interactive controls in `_layout_holographic_controls()` to the exact measured pixel coordinates of the `1672×941` backdrop and style artwork hotspot buttons with transparent labels and neon hover/active borders so zero duplicate text/icons ever appear.
5. Support High-DPI scaling and Low / Balanced / High animation quality presets.

## Phase 3 & 4 — First-Launch 8-Step API Onboarding & OS Credential Isolation (`core/credential_store.py`, `ui.py`)
1. Implement `core/credential_store.py` using **Windows DPAPI (`crypt32.dll`) + Windows Credential Manager (`advapi32.dll`)** on Windows and machine-bound PBKDF2-HMAC-SHA256 Fernet encryption on Linux/macOS, plus user-scoped `%LOCALAPPDATA%\SILENT_V2` storage and log secret scrubbing (`sanitize_log_text`).
2. Upgrade `SetupOverlay` in `ui.py` to a guided 8-step holographic onboarding interface (Welcome -> OS Profile -> Provider Selection -> Masked API Key Entry -> Model Selection -> Live/Format Connection Test -> Secure DPAPI Save -> Launch SILENT V2) with Add, Update, and Remove API Key actions.

## Phase 5 — Feature Preservation & Verification
- Preserve and verify Gemini & multi-provider chat, voice I/O, microphone/speaker controls, Study Mode, Memory Center, QR pairing, and mobile web companion.

## Phase 6 & 7 — Standalone Windows Packaging & Code Protection
1. Create `SILENT-V2.spec` bundling all assets, web templates, icons, and hidden imports while excluding all user configs/keys/logs.
2. Create `installer/SILENT-V2-Installer.iss` for Inno Setup 6 to produce `SILENT-V2-Setup.exe` (installing binaries to `{autopf}\SILENT V2`, preserving user data in `%LOCALAPPDATA%\SILENT_V2` across upgrades).
3. Create `scripts/compile_protected_build.py` (bytecode optimization, docstring stripping, source exclusion, and optional Cython extension compilation for sensitive modules) and `BUILD_INSTALLER_WINDOWS.bat` / `scripts/build_windows_installer.ps1`.
