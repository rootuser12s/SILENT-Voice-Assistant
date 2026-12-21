@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title SILENT V2 — Standalone Windows EXE + Inno Setup Installer Builder

echo ============================================================================
echo  SILENT V2 — Repeatable Standalone Windows Packaging Pipeline
echo  Produces:
echo    1. dist\SILENT-V2\SILENT-V2.exe  (Standalone PyInstaller Application)
echo    2. dist\SILENT-V2-Setup.exe      (Single-File Inno Setup Windows Installer)
echo ============================================================================
echo.

where python >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Python 3.11+ was not found in PATH.
  pause
  exit /b 1
)

echo [Step 1/5] Sanitizing user state and verifying zero bundled API keys...
python scripts\verify_build_readiness.py --clean
if errorlevel 1 (
  echo [ERROR] Pre-build security/asset verification failed.
  pause
  exit /b 1
)

echo.
echo [Step 2/5] Installing/updating packaging dependencies (PyInstaller + requirements)...
python -m pip install --upgrade pip
if errorlevel 1 goto :failed
python -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto :failed

echo.
echo [Step 3/5] Compiling optimized bytecode (optimize=2)...
python scripts\compile_protected_build.py
if errorlevel 1 goto :failed

echo.
echo [Step 4/5] Building standalone application via SILENT-V2.spec...
python -m PyInstaller --noconfirm --clean SILENT-V2.spec
if errorlevel 1 goto :failed

echo.
echo [Step 5/5] Building single-file Windows installer (SILENT-V2-Setup.exe) via Inno Setup...
set "ISCC_EXE="
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC_EXE=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC_EXE=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC_EXE=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"

if defined ISCC_EXE (
  "%ISCC_EXE%" "installer\SILENT-V2-Installer.iss"
  if errorlevel 1 goto :failed
  echo.
  echo ============================================================================
  echo  SUCCESS: Standalone Installer Created:
  echo    dist\SILENT-V2-Setup.exe
  echo  SHA-256 Checksum:
  certutil -hashfile "dist\SILENT-V2-Setup.exe" SHA256
  echo ============================================================================
) else (
  echo.
  echo [NOTE] Inno Setup 6 (ISCC.exe) was not found in default paths.
  echo Standalone executable folder is ready at: dist\SILENT-V2\SILENT-V2.exe
  echo Install Inno Setup 6 from https://jrsoftware.org/isdl.php and re-run this script
  echo to compile dist\SILENT-V2-Setup.exe.
)

exit /b 0

:failed
echo.
echo [BUILD FAILED] Review the error output above.
pause
exit /b 1
