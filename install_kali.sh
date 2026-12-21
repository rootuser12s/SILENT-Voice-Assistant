#!/usr/bin/env bash
# ============================================================================
# SILENT V2 — Kali Linux / Debian / Ubuntu Installation Script
# ============================================================================
set -e
cd "$(dirname "$0")"

echo "====================================================="
echo "SILENT V2 - Kali Linux / Debian Setup"
echo "====================================================="

if ! command -v python3 >/dev/null 2>&1; then
    echo "Error: python3 not found. Install Python 3.11+ via: sudo apt update && sudo apt install -y python3 python3-venv python3-pip"
    exit 1
fi

echo "[1/4] Checking system audio & Qt dependencies (PipeWire / PulseAudio / PortAudio)..."
if command -v apt-get >/dev/null 2>&1; then
    echo "Tip: If PortAudio or Qt XCB libraries are missing, install them with:"
    echo "  sudo apt-get update && sudo apt-get install -y libportaudio2 portaudio19-dev pulseaudio-utils libxcb-cursor0 scrot"
fi

echo "[2/4] Creating Python virtual environment (.venv)..."
if [ ! -d ".venv" ]; then
    python3 -m venv .venv
fi
source .venv/bin/activate

echo "[3/4] Installing Python dependencies..."
python -m pip install --upgrade pip setuptools wheel
python -m pip install -r requirements.txt

echo "[4/4] Installing Playwright browser engines (optional for browser automation)..."
python -m playwright install chromium firefox || echo "WARNING: Playwright browser install skipped or failed; manual install available later."

chmod +x run_kali.sh test_kali.sh 2>/dev/null || true
echo ""
echo "Setup complete! Run ./run_kali.sh to start SILENT V2."
