# SILENT V2 — INSTALLATION & WINDOWS PACKAGING INSTRUCTIONS (`INSTALLATION_INSTRUCTIONS.md`)

## 1. End-User Installation on Windows (No Python Required)
When distributing `SILENT-V2-Setup.exe` to end users:
1. Double-click **`SILENT-V2-Setup.exe`**.
2. Choose the installation directory (defaults to `C:\Program Files\SILENT V2` or `%LOCALAPPDATA%\Programs\SILENT V2`) and optionally enable the **Create a desktop shortcut** checkbox.
3. Click **Install** and then **Finish** to launch **SILENT V2**.
4. On first launch, the **8-Step Holographic Onboarding Screen** opens automatically so the user can select their OS profile and enter their personal API key.
   - **Application Binaries**: Installed under `{autopf}\SILENT V2`.
   - **User Configuration & Memory**: Stored separately under `%LOCALAPPDATA%\SILENT_V2` (`C:\Users\<User>\AppData\Local\SILENT_V2`), preserving settings and memory across upgrades.

---

## 2. Rebuilding `SILENT-V2.exe` and `SILENT-V2-Setup.exe` from VS Code / Terminal on Windows
Because PyInstaller and Inno Setup (`ISCC.exe`) must run on a native Windows host to bundle Windows `.dll` / `.pyd` binaries and compile the Windows `.exe` installer:

### Prerequisites on the Developer Build Machine (Windows 10/11 64-bit)
1. **Python 3.11, 3.12, or 3.13 (64-bit)** with `pip` enabled in `PATH`.
2. **Inno Setup 6** installed from [https://jrsoftware.org/isdl.php](https://jrsoftware.org/isdl.php) (default path: `C:\Program Files (x86)\Inno Setup 6\ISCC.exe`).

### One-Command Repeatable Build (Command Prompt or VS Code Terminal)
```bat
BUILD_INSTALLER_WINDOWS.bat
```
Or in PowerShell:
```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_windows_installer.ps1
```

### What the Build Pipeline Executes Automatically
1. `python scripts\verify_build_readiness.py --clean` — Wipes any local developer config/keys (`config/api_keys.json`, `config/providers.json`, `config/.VaultSalt.bin`) and verifies 100% of required assets and zero leaked API keys.
2. `python -m pip install -r requirements.txt pyinstaller` — Ensures all runtime and packaging dependencies are installed.
3. `python scripts\compile_protected_build.py` — Compiles all Python modules with `optimize=2` (stripping docstrings and assertions).
4. `python -m PyInstaller --noconfirm --clean SILENT-V2.spec` — Produces the standalone application bundle in `dist\SILENT-V2\SILENT-V2.exe`.
5. `ISCC.exe installer\SILENT-V2-Installer.iss` — Packages `dist\SILENT-V2\*` into the single redistributable installer **`dist\SILENT-V2-Setup.exe`** and prints its SHA-256 checksum.
