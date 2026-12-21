@echo off
setlocal
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0CREATE_SHORTCUT.ps1"
if errorlevel 1 (
  echo Could not create shortcut. Ensure Windows Script Host is available and try again.
  if /I not "%~1"=="/quiet" pause
  exit /b 1
)
if /I not "%~1"=="/quiet" pause
