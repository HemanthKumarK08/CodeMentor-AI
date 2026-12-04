#!/usr/bin/env bash
# ==============================================================================
# CodeMentor AI - Local Frontend Startup Script (macOS / Apple Silicon)
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "${SCRIPT_DIR}/frontend"

if [ ! -d "node_modules" ]; then
    echo "❌ Error: node_modules not found in frontend/ directory."
    echo "Run: cd frontend && npm install"
    exit 1
fi

echo "========================================================================"
echo " Starting CodeMentor AI Frontend..."
echo " - Local Host:   http://127.0.0.1:5173"
echo " - Proxy Target: http://127.0.0.1:8000/api"
echo " - Press Ctrl+C to stop"
echo "========================================================================"

exec npm run dev -- --host 127.0.0.1 --port 5173
