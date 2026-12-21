# SILENT V2 — Advanced AI Assistant (Holographic Command Center)

**SILENT V2** is a modular, voice-first and text-enabled AI desktop assistant powered by **Google Gemini** and **Gemini Live** streaming audio. It launches directly into a single **Holographic AI Command Center** interface engineered to match the reference design (`Silent V2_ Holographic AI Command Center.png`).

## Key Capabilities

- **Single Unified Holographic Command Center GUI**: Launches directly into the holographic command center with zero legacy GUI switching or duplicate headers/footers.
- **Central Female AI Avatar with Speech-Synchronized Lipsync**:
  - Natural eyelid blinking (periodic single and double blinks), subtle breathing, and organic head/body sway.
  - Real-time speech-synchronized mouth articulation driven by `_pcm_visemes` (F1 jaw openness and F2 lip width at 20 ms / 50 FPS resolution) fused with `VisemeStream` transcript phonemes and scheduled against actual speaker output timestamps.
  - Mouth rests naturally closed when silent and stops immediately upon audio interruption or barge-in.
- **Preserved Background Eye Hologram with Water-Ripple Animation**:
  - Preserves the exact original eye artwork (`assets/eyes_hologram.webp`) behind the central avatar and applies a continuous, gentle water-ripple / horizontal wave displacement (`EyeRippleEngine`).
- **360° Rotating Holographic Neural Brain & Reactor Core**:
  - Smooth continuous rotation, 720 pulsing synaptic nodes, 512 seeded electric lightning paths drawn in bounded adaptive batches, orbital rings, and a rotating bottom-left Reactor Core with telemetry bars.
- **Low-Latency Voice & Real Microphone Waveform**:
  - Captures 16 kHz mono PCM (with automatic native-rate fallback and resampling from 44.1 kHz / 48 kHz) and drives both the bottom-left green `Mic Status` waveform and bottom-center symmetrical cyan `Listening... Speak now...` waveforms from real microphone RMS levels.
  - Adaptive <= 25 ms one-time playback priming and <= 80 ms write batches with `EchoGuard` room-tail suppression.
- **Movable Panels & Layout Persistence**:
  - Drag any holographic card by its top header bar; positions persist to `config/api_keys.json` and can be restored to the exact reference layout anytime via **⊞ Reset Layout**.
- **27+ Action Tools, Memory & Unforgeable Security Gate**:
  - Built-in action discovery (`actions/*.py`), bounded session & long-term memory (`memory/`), and an unforgeable UI confirmation banner (`core/confirm.py`) for power (`Shutdown`, `Restart`), destructive file operations, and high-risk shell commands.

## Directory Structure

- `main.py` — Application entry point, Gemini Live streaming loop, audio capture/playback, viseme extraction, and tool dispatch.
- `ui.py` & `gui/` — Unified Holographic Command Center GUI (`HolographicCommandCenter` / `HybridBrainDashboard`, `gui/animations.py`, `gui/panels.py`, `gui/overlays.py`).
- `core/` — Core services: `avatar_face_engine.py`, `sys_metrics.py`, `offscreen_renderer.py`, `qt_headless.py`, `gemini.py`, `audio_devices.py`, `audio_streaming.py`, `viseme.py`, `echo.py`, `confirm.py`, `command_risk.py`, `silent_bridge.py`, `action_loader.py`, `plugin_loader.py`, `network_diagnostics.py`.
- `actions/` — 27 self-describing tool modules (`open_app`, `web_search`, `browser_control`, `file_controller`, `file_processor`, `excel_live`, `code_helper`, `dev_agent`, `computer_settings`, `computer_control`, `desktop`, `terminal`, `system_monitor`, `screen_processor`, `send_message`, `email_sender`, `github_tools`, `reminder`, `weather_report`, `youtube_video`, `video_player`, etc.).
- `memory/` — `config_manager.py` (settings, voices, volume, performance modes, panel layout) and `memory_manager.py` (long-term & bounded session memory).
- `dashboard/` — Encrypted FastAPI remote web/phone dashboard (`server.py`, `static/app.html`, `static/login.html`).
- `assets/` — Holographic visual assets (`hologram_backdrop.webp`, `eyes_hologram.webp`, `avatar_center.webp`, `avatar_thumb.png`, `logo_shield.png`, `brain_blue.webp`, `brain_command_center.webp`).

## Installation & Startup Instructions

### Windows 10 / 11

1. Install **Python 3.11, 3.12, or 3.13** from [python.org](https://www.python.org/downloads/windows/) and check **"Add python.exe to PATH"**.
2. Run **`INSTALL_WINDOWS.bat`** to create `.venv`, install all dependencies from `requirements.txt`, install Playwright browsers, and create a desktop shortcut (`SILENT V2.lnk`).
3. Run **`RUN_WINDOWS.bat`** to launch SILENT V2 directly into the Holographic Command Center.
4. Run **`TEST_WINDOWS.bat`** to execute the automated compilation, unit, regression, and GUI verification suite.

### Kali Linux / Debian / Ubuntu

1. Install system audio and Qt libraries if not already present:
   ```bash
   sudo apt-get update && sudo apt-get install -y python3 python3-venv python3-pip libportaudio2 portaudio19-dev pulseaudio-utils libxcb-cursor0 scrot
   ```
2. Run the installation script:
   ```bash
   chmod +x install_kali.sh run_kali.sh test_kali.sh
   ./install_kali.sh
   ```
3. Launch SILENT V2:
   ```bash
   ./run_kali.sh
   ```
4. Run the automated verification suite:
   ```bash
   ./test_kali.sh
   ```

## Gemini API Key Setup

1. Obtain a Gemini API key from [Google AI Studio](https://aistudio.google.com/app/apikey).
2. Either:
   - Launch SILENT V2 and enter your key in the first-run **Setup Overlay** (or click **☁ API** in the top-right panel at any time), **or**
   - Set the environment variable `GEMINI_API_KEY=your_key_here`, **or**
   - Copy `.env.example` to `.env` and populate `GEMINI_API_KEY`.
3. Never commit `config/api_keys.json` or `.env` to version control.

## GUI Settings & Controls Guide

- **Left Navigation (`Chat`, `Settings`, `Memory`, `Tools`, `About`)**:
  - **Chat**: Focuses the `Chat with Silent...` conversation panel. Type any command and press `Enter` or click `➤`.
  - **Settings**: Opens the Setup & Configuration drawer (`Audio Devices`, `Voice Settings`, `Customize Assistant`, `Neural Brain HUD`, `Remote Control`, `Auto-Start`).
  - **Memory**: Opens the interactive Memory Manager to inspect, search, or forget saved facts.
  - **Tools**: Opens the Action & Tool Registry Explorer to search all discovered tools and execute commands directly.
  - **About**: Displays architecture details, developer attribution (`Salman Sir`), and runtime info.
- **Voice Options Panel (Right)**:
  - **Voice Dropdown**: Switch between `Female (Natural)` (`Kore`), `Female (Warm - Aoede)`, `Female (Clear - Leda)`, `Male (Deep - Charon)`, `Male (Balanced - Orus)`, `Male (Strong - Fenrir)`, `Neutral (Bright - Puck)`, and `Neutral (Calm - Zephyr)`. Changes persist immediately and reconnect the Gemini Live voice session.
  - **Volume Slider (`0%–100%`)**: Adjusts real-time PCM output amplitude during speech playback and updates OS master volume where supported.
- **Mic Status Panel (Bottom-Left)**:
  - Click the large glowing **🎙** button or **Mute** pill (`[F4]` shortcut) to mute/unmute the microphone.
  - Click **Sleep** to toggle standby mode, or **Settings** to select a specific microphone or speaker endpoint.
- **Quick Actions Panel (Bottom-Right)**:
  - **Screenshot**: Captures the screen to `screenshots/silent_v2_screenshot_<timestamp>.png`.
  - **Open App**: Opens the application launcher dialog.
  - **Shutdown / Restart**: Raises the on-screen confirmation banner (`ConfirmBanner`); no power action executes unless you explicitly click **CONFIRM**.
- **Movable Panels & Reset Layout**:
  - Drag any panel by its top title bar to reposition it. Click **⊞ Reset Layout** in the top-right bar to restore the default screenshot positions.

## Troubleshooting

### Microphone Troubleshooting
- **Waveform stays flat**: Click **⚙ Settings** inside the `Mic Status` panel (or run `DIAGNOSE_AUDIO.bat` / `python diagnose_audio.py`) and select your physical microphone instead of "System default".
- **Sample rate errors**: SILENT V2 automatically probes 16 kHz first and falls back to your microphone's native rate (44.1 kHz or 48 kHz) with real-time resampling to 16 kHz PCM.
- **Windows microphone privacy**: Ensure **Settings → Privacy & security → Microphone → Let desktop apps access your microphone** is turned **On**.

### Speaker Troubleshooting
- **No voice output**: Check the **VOICE OPTIONS** volume slider (ensure it is above `0%`, default `80%`) and open **Settings → Audio Devices** to verify the selected output endpoint.
- **Audio underruns on unstable networks**: SILENT V2 uses a 25 ms adaptive pre-buffer and logs `AUDIO: Playback underrun detected` in chat if network packet delivery stalls.

### Phone Connection Instructions
1. Ensure your PC and phone are on the same local Wi-Fi network.
2. Click **☎ Phone** in the top-right bar (or **Remote Control** in Settings) to open the pairing overlay with a QR code and one-time AES-256 session key.
3. Scan the QR code on your phone (or open the displayed `https://<local-ip>:8765` URL and enter the key).
4. Once authenticated, the status updates to **▣ PHONE LINK · CONNECTED**, enabling remote text commands, file uploads, and encrypted mobile microphone relay.
