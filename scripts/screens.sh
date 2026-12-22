#!/usr/bin/env bash
# Every web screen in a real browser on the large data of scripts/volume.py (run that first).
# Usage: bash scripts/screens.sh   (ONLY=<part of a path>, TOP=<rows>, MAX_FREEZE_MS, MAX_NODES)
set -euo pipefail
cd "$(dirname "$0")/.."

URL="$(uv run --quiet python -c 'from buildowl.core.config import database_url; print(database_url())')"
export BUILDOWL_DATABASE_URL="${URL}_volume" BUILDOWL_COOKIE_SECURE=0
E2E_EMAIL="$(sed -n 's/^EMAIL, PASSWORD = "\(.*\)", ".*"/\1/p' scripts/volume.py)"
E2E_PASSWORD="$(sed -n 's/^EMAIL, PASSWORD = ".*", "\(.*\)"/\1/p' scripts/volume.py)"
export E2E_EMAIL E2E_PASSWORD
LOG="${TMPDIR:-/tmp}/buildowl-screens"
mkdir -p "$LOG"
[ "${SKIP_BUILD:-0}" = 1 ] || (cd apps/web && pnpm build >"$LOG/build.log" 2>&1)

pids=()
cleanup() { for p in "${pids[@]}"; do pkill -P "$p" 2>/dev/null || true; kill "$p" 2>/dev/null || true; done; }
trap cleanup EXIT
uv run buildowl api --workers 2 >"$LOG/api.log" 2>&1 &
pids+=($!)
(cd apps/web && exec node node_modules/vite/bin/vite.js preview --host 127.0.0.1 --port 4173 --strictPort) >"$LOG/preview.log" 2>&1 &
pids+=($!)
for url in http://127.0.0.1:8000/api/v1/health http://127.0.0.1:4173/; do
  timeout 30 sh -c "until curl -fs -o /dev/null $url; do sleep 0.5; done" || { tail -n 20 "$LOG"/*.log >&2; exit 1; }
done
E2E_URL=http://127.0.0.1:4173 node apps/web/e2e/volume.screens.mjs
