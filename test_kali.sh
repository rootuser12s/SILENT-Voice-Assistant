#!/usr/bin/env bash
# ============================================================================
# SILENT V2 — Kali Linux / Linux Automated Test Suite
# ============================================================================
set -e
cd "$(dirname "$0")"

if [ -f ".venv/bin/activate" ]; then
    source .venv/bin/activate
fi

echo "====================================================="
echo "SILENT V2 — Complete Automated Verification Suite"
echo "====================================================="

python3 -m compileall -q main.py ui.py gui memory core actions plugins dashboard
python3 silent_v2_all_in_one.py
python3 test_brain_empathy_audio.py
python3 test_silent_fixes.py
python3 test_personalization_files.py
python3 test_terminal_action.py
python3 silent_v2_integration_test.py
python3 test_action_discovery.py
python3 test_voice_commands.py
python3 test_hybrid_dashboard_regression.py
python3 test_final_dashboard_regression.py
python3 test_professional_dashboard_gui.py
python3 test_session_memory_regression.py
python3 test_lossless_audio_playback_regression.py
python3 test_holographic_command_center_v2.py

echo ""
echo "All SILENT V2 automated checks passed!"
