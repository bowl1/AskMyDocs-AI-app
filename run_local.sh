#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
BACKEND_PORT="${BACKEND_PORT:-8000}"
[[ "$BACKEND_PORT" =~ ^[0-9]+$ ]] && (( BACKEND_PORT > 0 && BACKEND_PORT < 65536 )) || { echo 'Invalid BACKEND_PORT' >&2; exit 1; }
[[ -x chatbox-backend/.venv/bin/python ]] || { echo 'Run uv sync --project chatbox-backend first.' >&2; exit 1; }
root="$PWD"
backend_pid=''
frontend_pid=''
cleanup() {
  trap - EXIT INT TERM
  [[ -z "$frontend_pid" ]] || kill "$frontend_pid" 2>/dev/null || true
  [[ -z "$backend_pid" ]] || kill "$backend_pid" 2>/dev/null || true
  wait 2>/dev/null || true
}
trap cleanup EXIT INT TERM
(cd chatbox-backend && exec "$root/chatbox-backend/.venv/bin/python" -m uvicorn main:app --host 127.0.0.1 --port "$BACKEND_PORT") &
backend_pid=$!
for ((i=0; i<30; i++)); do
  kill -0 "$backend_pid" 2>/dev/null || { echo 'Backend failed to start.' >&2; exit 1; }
  if curl --fail --silent "http://127.0.0.1:$BACKEND_PORT/ready" >/dev/null; then break; fi
  sleep 1
done
curl --fail --silent "http://127.0.0.1:$BACKEND_PORT/ready" >/dev/null || { echo 'Backend not ready; check .env and storage.' >&2; exit 1; }
(cd chatbox-frontend && VITE_API_URL="http://127.0.0.1:$BACKEND_PORT" exec node node_modules/vite/bin/vite.js --host 127.0.0.1) &
frontend_pid=$!
wait "$frontend_pid"
