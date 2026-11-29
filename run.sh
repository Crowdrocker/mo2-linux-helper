#!/usr/bin/env bash
# WS Control Center launcher
set -e
cd "$(dirname "$0")"
PORT="${PORT:-8787}"
echo "◈ WS Control Center → http://localhost:${PORT}"
exec python3 -m uvicorn server:app --host 0.0.0.0 --port "${PORT}"
