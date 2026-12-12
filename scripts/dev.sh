#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

if [ -f .env ]; then
  set -a
  . ./.env
  set +a
fi

API_PORT="${API_PORT:-8000}"
API_HOST="${API_HOST:-0.0.0.0}"
mkdir -p data

uv sync --project services/api
if [ -f services/api/alembic.ini ]; then
  uv run --project services/api alembic -c services/api/alembic.ini upgrade head
fi

PIDS=()
cleanup() {
  for pid in "${PIDS[@]:-}"; do
    kill "$pid" 2>/dev/null || true
  done
}
trap cleanup EXIT

uv run --project services/api uvicorn app.main:app --host "$API_HOST" --port "$API_PORT" &
PIDS+=($!)

for _ in $(seq 1 60); do
  if curl -fsS "http://127.0.0.1:${API_PORT}/health" >/dev/null 2>&1; then
    break
  fi
  sleep 0.5
done

if [ -f apps/web/package.json ]; then
  pnpm install
  pnpm --filter web dev &
  PIDS+=($!)
  LAN_IP="$(hostname -I 2>/dev/null | awk '{print $1}')"
  echo "API http://${LAN_IP:-127.0.0.1}:${API_PORT}  WEB http://${LAN_IP:-127.0.0.1}:3000"
else
  echo "API http://127.0.0.1:${API_PORT}  （前端尚未创建）"
fi

wait
