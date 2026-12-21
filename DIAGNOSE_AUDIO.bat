@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run INSTALL_WINDOWS.bat first.
  pause
  exit /b 1
)
call .venv\Scripts\activate.bat
python diagnose_audio.py
set RESULT=%ERRORLEVEL%
echo.
if not "%RESULT%"=="0" echo Audio diagnostic returned code %RESULT%. See the guidance above.
pause
exit /b %RESULT%
