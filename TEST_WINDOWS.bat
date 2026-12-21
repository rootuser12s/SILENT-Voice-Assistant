@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" call .venv\Scripts\activate.bat
where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Run INSTALL_WINDOWS.bat first.
  pause
  exit /b 1
)
echo =====================================================
echo SILENT V2 - automated checks (does not launch the app)
echo =====================================================
python -m compileall -q main.py ui.py gui memory core actions plugins dashboard
if errorlevel 1 goto :error
python silent_v2_all_in_one.py
if errorlevel 1 goto :error
python test_brain_empathy_audio.py
if errorlevel 1 goto :error
python test_silent_fixes.py
if errorlevel 1 goto :error
python test_personalization_files.py
if errorlevel 1 goto :error
python test_terminal_action.py
if errorlevel 1 goto :error
python silent_v2_integration_test.py
if errorlevel 1 goto :error
python test_action_discovery.py
if errorlevel 1 goto :error
python test_voice_commands.py
if errorlevel 1 goto :error
python test_hybrid_dashboard_regression.py
if errorlevel 1 goto :error
python test_final_dashboard_regression.py
if errorlevel 1 goto :error
python test_professional_dashboard_gui.py
if errorlevel 1 goto :error
python test_session_memory_regression.py
if errorlevel 1 goto :error
python test_lossless_audio_playback_regression.py
if errorlevel 1 goto :error
python test_holographic_command_center_v2.py
if errorlevel 1 goto :error
echo.
echo All available SILENT V2 automated checks passed.
pause
exit /b 0
:error
echo.
echo A test failed. Save this output and send it with logs\startup.log if available.
pause
exit /b 1
