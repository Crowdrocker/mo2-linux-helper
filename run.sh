#!/usr/bin/env bash
# Start the WS Control Center backend.
#
# Honours UVICORN_HOST / UVICORN_PORT (set by the Tauri shell and the NixOS
# module) and falls back to PORT / 8787 for plain `./run.sh`.
set -e
cd "$(dirname "$0")"

HOST="${UVICORN_HOST:-${HOST:-0.0.0.0}}"
PORT="${UVICORN_PORT:-${PORT:-8787}}"

echo "◈ WS Control Center → http://${HOST}:${PORT}"
exec python3 -m uvicorn server:app --host "${HOST}" --port "${PORT}"
