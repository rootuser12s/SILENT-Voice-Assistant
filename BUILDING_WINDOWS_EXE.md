# Building a distributable SILENT V2 EXE (Windows)

## Before building

- Build on Windows. PyInstaller does not produce a Windows `.exe` when run on Kali/Linux.
- Use Python 3.12 or 3.13 for the best compatibility with this project.
- Test the normal source app first: `python main.py`.
- Never put a real Gemini API key in the source tree or bundle.

## Build

1. Extract the project ZIP to a normal folder, e.g. `C:\SILENT-V2`.
2. Install Python 3.12/3.13 and enable **Add Python to PATH**.
3. Double-click `BUILD_EXE_WINDOWS.bat`.
4. When successful, the executable is `dist\SILENT-V2.exe`.
5. Copy that EXE to a clean Windows test machine and test first-run API-key setup, voice/mic, speaker output, file search/open, and any feature you plan to distribute.
6. Distribute only `dist\SILENT-V2.exe` (plus a short README if desired). Each user must provide their own Gemini API key.

## Important limits

- This environment cannot validate the final Windows executable on a real Windows host; build and smoke-test it on Windows before sharing.
- PyInstaller bundles the runtime and dependencies; a one-file build is convenient but can start more slowly and some security tools may flag unsigned binaries. Code signing helps trust.
- PyInstaller does not provide strong source-code secrecy: bundled Python bytecode can be reverse-engineered. Do not embed API keys, private certificates, or other secrets. For stronger IP protection, consider compiling sensitive modules with Cython and signing the executable, but that still is not perfect secrecy.
- The app stores local settings and memory beside the EXE in `config\` and `memory\`. Make sure the install folder is writable, or update the app to use `%LOCALAPPDATA%` before distributing it widely. Do not send your own `config\api_keys.json` or `memory\long_term.json`.
- Smart App Control/Defender reputation warnings can still appear for an unsigned, newly built EXE. Do not disable security controls for other users; sign the app and distribute a hash from a trusted channel.
