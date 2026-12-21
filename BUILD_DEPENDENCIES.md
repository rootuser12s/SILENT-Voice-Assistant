# SILENT V2 — BUILD & RUNTIME DEPENDENCIES (`BUILD_DEPENDENCIES.md`)

## 1. Core Runtime Dependencies (`requirements.txt`)
- **GUI & Graphics**: `PyQt6>=6.5.0`, `PyQt6-Qt6`, `PyQt6-sip`, `Pillow>=10.0.0`, `opencv-python>=4.8.0`, `numpy>=1.24.0`
- **AI & Networking**: `google-genai>=0.3.0`, `openai>=1.12.0`, `httpx>=0.27.0`, `requests>=2.31.0`, `websockets>=12.0`
- **Audio & Speech**: `sounddevice>=0.4.6`, `PyAudio>=0.2.14` (optional WASAPI fallback), `edge-tts>=6.1.9`, `pyttsx3>=2.90`, `SpeechRecognition>=3.10.0`
- **Documents & Study Mode**: `pypdf>=4.0.0`, `python-docx>=1.1.0`, `python-pptx>=0.6.23`
- **Security, System & Mobile Server**: `cryptography>=41.0.0`, `psutil>=5.9.0`, `qrcode>=7.4.2`

## 2. Native Windows Build & Packaging Tools
- **Python Runtime**: Python 3.11, 3.12, or 3.13 (64-bit Windows)
- **Executable Packager**: `pyinstaller>=6.3.0` (configured via `SILENT-V2.spec`)
- **Windows Installer Compiler**: **Inno Setup 6** (`ISCC.exe`, configured via `installer/SILENT-V2-Installer.iss`) to generate the single redistributable installer `SILENT-V2-Setup.exe`
- **Native Windows APIs Used via `ctypes`**:
  - `crypt32.dll` (`CryptProtectData` / `CryptUnprotectData` for Windows DPAPI credential encryption)
  - `advapi32.dll` (`CredWriteW` / `CredReadW` / `CredDeleteW` for Windows Credential Manager integration)
  - `user32.dll` / `shcore.dll` (High-DPI awareness & system power/lock actions)
