# SILENT V2 — KNOWN LIMITATIONS & HONESTY DISCLOSURE (`KNOWN_LIMITATIONS.md`)

1. **Building `SILENT-V2-Setup.exe` Requires Running `BUILD_INSTALLER_WINDOWS.bat` on Windows**:
   - PyInstaller and Inno Setup (`ISCC.exe`) are native Windows packaging tools and cannot cross-compile Windows `.exe` / `.dll` binaries from inside an offline Linux container.
   - All packaging specifications (`SILENT-V2.spec`, `installer/SILENT-V2-Installer.iss`), pre-build security gates (`scripts/verify_build_readiness.py`), bytecode optimizers (`scripts/compile_protected_build.py`), and one-click build scripts (`BUILD_INSTALLER_WINDOWS.bat`, `scripts/build_windows_installer.ps1`) are included and verified in the project root. Run `BUILD_INSTALLER_WINDOWS.bat` in VS Code or Command Prompt on Windows to produce `dist\SILENT-V2-Setup.exe`.
2. **Code Protection & Reverse-Engineering Resistance**:
   - Python executables packaged with PyInstaller are compiled with `optimize=2` (stripping docstrings and assertions) and exclude raw `.py` source files and developer secrets. As noted in Phase 7, no Python executable can be made mathematically impossible to reverse-engineer; therefore, **zero developer secrets or API keys are ever embedded in the binary**, and each user's personal API key is encrypted locally via Windows DPAPI (`CryptProtectData`).
3. **External Cloud AI Providers & Messaging Connectors**:
   - Cloud AI providers require each user to enter their own API key on first launch (or use local **Ollama** for offline inference).
   - External messaging/email connectors (`WhatsApp`, `Instagram`, `Gmail`, `Outlook`) honestly report `awaiting_configuration` until credentials are configured in the **App Connections Center**.
