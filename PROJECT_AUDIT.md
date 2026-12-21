# SILENT V2 — PHASE 1 COMPLETE PROJECT AUDIT (`PROJECT_AUDIT.md`)

## 1. Architecture & Entry Points
- **Primary Desktop Entry Point**: `main.py` (`3,100+` lines) — Initializes audio streams, wake-word listener, plugin/action loader, local mobile companion server (`dashboard/server.py`), and launches the PyQt6 desktop interface (`JarvisUI` / `MainWindow` in `ui.py`).
- **GUI Framework & Rendering Architecture**:
  - `ui.py`: PyQt6 (`QMainWindow` -> `QStackedWidget` -> `HybridBrainDashboard`) with a headless fallback shim (`core/qt_headless.py`) for CI/Linux container testing.
  - `core/offscreen_renderer.py`: `HolographicSceneCompositor` renders the 60/30 FPS animated 1672×941 holographic scene (`assets/hologram_backdrop.webp`, 3D rotating brain `self._brain_crop_rgb`, rippling background eyes `core/avatar_face_engine.py:EyeRippleEngine`, audio-synchronized female avatar `FemaleAvatarController`, electric arcs, reactor core, and live system telemetry) inside `HybridBrainDashboard.paintEvent()`.
- **Startup & API Configuration**:
  - `SetupOverlay` (`ui.py`) + `APIManagerOverlay` (`ui.py`) + `core/api_manager.py` + `memory/config_manager.py`.
- **Voice, Audio & Viseme Pipeline**:
  - `core/audio_devices.py` (WASAPI / PortAudio / SoundDevice enumeration & fallback), `core/stt.py`, `core/tts.py`, `core/echo.py` (acoustic echo cancellation), `core/viseme.py` (real-time RMS energy & phoneme envelope extraction for avatar mouth sync), and `core/wake_word.py`.
- **Memory & Adaptive Learning**:
  - `memory/memory_manager.py`, `memory/long_term.json`, and `core/adaptive_learning.py` (explicit verified memory save/delete with post-deletion verification and audit logging).
- **Mobile Companion & QR Pairing**:
  - `dashboard/server.py` (HTTPS/HTTP local LAN server with HMAC session tokens, QR generation, `/api/status`, `/api/disconnect`, `/api/revoke-devices`), `dashboard/static/login.html`, and `dashboard/static/app.html`.

---

## 2. Root-Cause Diagnosis of the Broken GUI (`Screenshot 2026-11-10 153654.jpg`)

### Defect 1: Huge Black Vertical Rectangle Covering the Center (`x = 29.2%..71.7%`, `y = 0%..100%`)
- **Measured Evidence from Screenshot**:
  - Resolution: `1024×538`.
  - Solid black vertical slab spanning columns `x = 299..734` (`0.292 * W` to `0.717 * W`) and rows `y = 0..538` (`0.0` to `1.0 * H`) with pixel color `RGB(1, 6, 10)` (`#00060a`).
- **Exact Root Cause in `ui.py`**:
  1. In `HybridBrainDashboard.__init__` (`ui.py`, line 5046), a 3-column `QHBoxLayout` (`body`) with stretch ratios `3 : 5 : 3` (`3/11 = 27.3%`, `5/11 = 45.5%`, `3/11 = 27.3%`) was attached to `self`.
  2. Inside the middle column (`center_col`, stretch `5`, spanning `x = 29.2%..71.7%`), line 5300 created an unnamed child widget:
     ```python
     center_stage = QWidget(self)
     stage_lay = QVBoxLayout(center_stage)
     stage_lay.addWidget(self.eye_visual, 2)
     stage_lay.addWidget(self.avatar_visual, 5)
     center_col.addWidget(center_stage, 7)
     ```
  3. In `_configure_reference_canvas_overlay()` (`ui.py`, line 5647), `self.eye_visual` and `self.avatar_visual` were hidden, **but their parent container `center_stage` was NEVER hidden**.
  4. In `MainWindow.__init__` (`ui.py`, line 6313), an unqualified stylesheet `central.setStyleSheet(f"background: {C.BG};")` (`C.BG = "#00060a"`) was set on the central widget. In Qt Style Sheets, an unqualified `background` rule cascades to all descendant `QWidget` instances—causing `center_stage` to paint an opaque `#00060a` black rectangle directly over the center `42.5%` of `HybridBrainDashboard.paintEvent()`.

### Defect 2: Duplicated / Overlapping Controls (`Chat`, `Type a message...`, `Mute/Sleep/Settings`, `Voice Options`, `Top-Right Controls`)
- **Exact Root Cause in `ui.py`**:
  1. **Coordinate System Mismatch**: `_layout_holographic_controls()` used normalized coordinates from an earlier layout without the bottom capability bar (`ny` off by `4.5%–6.0%`), placing Qt widgets (`self.chat_input`, `self.mute_pill_btn`, `self.voice_combo`, `self.volume_slider`, `self.qa_*_btn`, `self.mic_btn`) slightly above or below their corresponding slots in `assets/hologram_backdrop.webp` (`1672×941`).
  2. **Visible Widget Text Over Baked-In Artwork**: `QPushButton` controls (`nav_*_btn`, `mic_btn`, `mute/sleep/settings`, `qa_*_btn`) rendered visible system font/emoji labels on top of the high-resolution neon labels already present in the backdrop artwork.
  3. **Top-Right Header Collision**: `self.settings_btn` (`nx=0.930..0.982, ny=0.098`) was placed at the exact same coordinates as `self.min_btn`, `self.max_btn`, and `self.close_btn` (`nx=0.920..0.978, ny=0.098`).

---

## 3. Root-Cause Diagnosis of Credential Storage & Windows Packaging Gaps
1. **User-Data Directory Isolation for Program Files Installation**:
   - Storing mutable files (`config/api_keys.json`, `memory/long_term.json`, `logs/`) relative to `sys.executable` fails when installed under `C:\Program Files\SILENT V2\` without Administrator rights and risks overwriting config during upgrades.
   - **Fix**: Store mutable user configuration, encrypted credentials, memory, and logs under `%LOCALAPPDATA%\SILENT_V2` on Windows (`~/.local/share/SILENT_V2` on Linux, `~/Library/Application Support/SILENT_V2` on macOS) when running as a frozen packaged app, while resolving read-only bundled assets (`assets/`, `dashboard/static/`, `core/prompt.txt`) via `sys._MEIPASS` / `Path(sys.executable).parent`.
2. **OS-Protected API Key Storage**:
   - API keys must be encrypted at rest using **Windows DPAPI (`CryptProtectData` / `CryptUnprotectData` via `ctypes.windll.crypt32`)** on Windows (with authenticated PBKDF2-HMAC-SHA256 + Fernet machine-bound encryption on Linux/macOS), masked in all UI views, and scrubbed from all log output.
