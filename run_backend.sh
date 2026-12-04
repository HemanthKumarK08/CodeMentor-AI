#!/usr/bin/env bash
# ==============================================================================
# CodeMentor AI - Local Backend Startup Script (macOS / Apple Silicon)
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "${SCRIPT_DIR}/backend"

if [ ! -d ".venv" ]; then
    echo "❌ Error: Virtual environment .venv not found in backend/ directory."
    echo "Run: cd backend && python3.11 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt"
    exit 1
fi

echo "========================================================================"
echo " Starting CodeMentor AI Backend..."
echo " - Local Host:   http://127.0.0.1:8000"
echo " - Health Check: http://127.0.0.1:8000/health"
echo " - API Docs:     http://127.0.0.1:8000/docs"
echo " - Press Ctrl+C to stop"
echo "========================================================================"

source .venv/bin/activate
exec uvicorn main:app --host 127.0.0.1 --port 8000 --reload
