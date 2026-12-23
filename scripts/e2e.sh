#!/usr/bin/env bash
# End-to-end smoke test of the web shell against a real API and a throwaway database.
# Usage: bash scripts/e2e.sh [test.mjs ...]   (run scripts/setup.sh first in a fresh container)
# E2E_OIDC_HOST: address of the fake identity provider (the Android test needs one that is not
# the web address, as in a real company).
set -euo pipefail
cd "$(dirname "$0")/.."

DB=buildowl_e2e
export BUILDOWL_DATABASE_URL="postgresql+asyncpg://buildowl:buildowl@localhost:5432/$DB"
export BUILDOWL_COOKIE_SECURE=0
export E2E_EMAIL=e2e@example.com
export E2E_PASSWORD="e2e-uzun-ve-guclu-parola"
export E2E_APPROVER=e2e-onay@example.com
export E2E_DEPUTY=vekil@example.com
OIDC_HOST="${E2E_OIDC_HOST:-127.0.0.1}"
LOG="${TMPDIR:-/tmp}/buildowl-e2e"
mkdir -p "$LOG"

PGPASSWORD=buildowl dropdb -h localhost -U buildowl --if-exists "$DB"
PGPASSWORD=buildowl createdb -h localhost -U buildowl "$DB"
uv run buildowl migrate >"$LOG/migrate.log" 2>&1
uv run buildowl seed >"$LOG/seed.log" 2>&1
BUILDOWL_NEW_PASSWORD="$E2E_PASSWORD" uv run buildowl create-user --email "$E2E_EMAIL" --name "E2E Kullanıcı" \
  >"$LOG/user.log" 2>&1
BUILDOWL_NEW_PASSWORD="$E2E_PASSWORD" uv run buildowl create-user --email "$E2E_APPROVER" --name "E2E Onaycı" \
  >>"$LOG/user.log" 2>&1
BUILDOWL_NEW_PASSWORD="$E2E_PASSWORD" uv run buildowl create-user --email "$E2E_DEPUTY" --name "E2E Vekil" \
  --role viewer >>"$LOG/user.log" 2>&1
# Assistant on, answered by the scripted fake provider (no network; D-134).
PGPASSWORD=buildowl psql -q -h localhost -U buildowl "$DB" -c \
  "INSERT INTO core_parameter (id, org_id, key, value) SELECT gen_random_uuid(), id, 'assistant.enabled', '1' FROM core_org" \
  >>"$LOG/seed.log" 2>&1

(cd apps/web && pnpm build >"$LOG/build.log" 2>&1)

pids=()
cleanup() { for p in "${pids[@]}"; do pkill -P "$p" 2>/dev/null || true; kill "$p" 2>/dev/null || true; done; }
trap cleanup EXIT
# Single sign-on against a local fake identity provider (tests/fake_oidc.py; no network).
uv run python -m tests.fake_oidc --host "$OIDC_HOST" --port 8099 --email "$E2E_EMAIL" >"$LOG/oidc.log" 2>&1 &
pids+=($!)
# Mail goes to a file (tests/fake_smtp.py; no network).
export E2E_MAILS="$LOG/mails.jsonl"
uv run python -m tests.fake_smtp --port 8025 --file "$E2E_MAILS" >"$LOG/smtp.log" 2>&1 &
pids+=($!)
BUILDOWL_SMTP_HOST=127.0.0.1 BUILDOWL_SMTP_PORT=8025 BUILDOWL_SMTP_TLS=none \
  BUILDOWL_SMTP_FROM=bildirim@example.com \
  BUILDOWL_OIDC_ISSUER="http://$OIDC_HOST:8099" BUILDOWL_OIDC_CLIENT_ID=buildowl-test \
  BUILDOWL_OIDC_CLIENT_SECRET=fake-client-secret BUILDOWL_OIDC_LABEL="Örnek Kimlik" \
  BUILDOWL_PUBLIC_URL=http://127.0.0.1:4173 BUILDOWL_ASSISTANT_PROVIDER=fake \
  uv run buildowl api >"$LOG/api.log" 2>&1 &
pids+=($!)
(cd apps/web && exec node node_modules/vite/bin/vite.js preview --host 127.0.0.1 --port 4173 --strictPort) >"$LOG/preview.log" 2>&1 &
pids+=($!)

for url in http://127.0.0.1:8000/api/v1/health http://127.0.0.1:4173/ \
  "http://$OIDC_HOST:8099/.well-known/openid-configuration"; do
  up=0
  for _ in $(seq 60); do curl -fs -o /dev/null "$url" && up=1 && break; sleep 0.5; done
  if [ "$up" = 0 ]; then
    echo "not reachable: $url" >&2
    tail -n 20 "$LOG"/{api,preview,oidc}.log >&2
    exit 1
  fi
done

curl -fsI http://127.0.0.1:4173/ | grep -qi '^content-security-policy:' \
  || { echo "the web server sends no Content-Security-Policy" >&2; exit 1; }

[ $# -gt 0 ] || set -- apps/web/e2e/*.e2e.mjs
for test in "$@"; do
  echo "# $test"
  E2E_URL=http://127.0.0.1:4173 node --import ./apps/web/e2e/csp-guard.mjs "$test"
done
