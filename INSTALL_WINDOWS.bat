@echo off
setlocal
cd /d "%~dp0"
echo =====================================================
echo SILENT V2 - Windows setup
echo =====================================================
where python >nul 2>nul
if errorlevel 1 (
  echo Python not found. Install Python 3.12 or 3.13 from https://www.python.org/downloads/windows/
  echo During setup, tick "Add python.exe to PATH".
  pause
  exit /b 1
)
python --version
if not exist ".venv\Scripts\python.exe" python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip setuptools wheel
if errorlevel 1 goto :error
python -m pip install -r requirements.txt
if errorlevel 1 goto :error
python -m playwright install chromium firefox
if errorlevel 1 echo WARNING: Playwright browser install failed. Browser automation may need a manual install.
echo.
echo Setup finished. Run RUN_WINDOWS.bat to launch SILENT V2.
call CREATE_SHORTCUT.bat /quiet
pause
exit /b 0
:error
echo Setup failed. Read the error above, then retry INSTALL_WINDOWS.bat.
pause
exit /b 1
