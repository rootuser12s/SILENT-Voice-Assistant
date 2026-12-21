@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run INSTALL_WINDOWS.bat first.
  pause
  exit /b 1
)
if not exist "logs" mkdir logs
call .venv\Scripts\activate.bat
echo =====================================================
echo SILENT V2 Professional - starting
echo Live console output is saved to logs\startup.log
echo =====================================================
python -u main.py > "logs\startup.log" 2>&1
set "APP_EXIT=%ERRORLEVEL%"
echo.
echo SILENT V2 exited with code %APP_EXIT%.
echo Last startup/runtime output follows:
echo =====================================================
type "logs\startup.log"
echo =====================================================
echo If the app closed unexpectedly, send logs\startup.log for diagnosis.
pause
exit /b %APP_EXIT%
