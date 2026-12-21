#!/usr/bin/env bash
# ============================================================================
# SILENT V2 — Kali Linux / Linux Startup Script
# ============================================================================
cd "$(dirname "$0")"

if [ -f ".venv/bin/activate" ]; then
    source .venv/bin/activate
fi

mkdir -p logs screenshots
echo "====================================================="
echo "SILENT V2 online — Starting Holographic Command Center"
echo "Runtime log: logs/startup.log"
echo "====================================================="

python3 -u main.py 2>&1 | tee "logs/startup.log"
