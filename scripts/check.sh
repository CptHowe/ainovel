#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

uv sync --project services/api
uv run --project services/api ruff check services/api
uv run --project services/api pytest services/api/tests -q

if [ -f apps/web/package.json ]; then
  pnpm install --frozen-lockfile
  pnpm --filter web lint
  pnpm --filter web typecheck
  pnpm --filter web test:run
fi
