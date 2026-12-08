#!/usr/bin/env bash
# Session setup: the container is ephemeral, run this at the start of EVERY session.
# - installs Python deps with uv
# - starts a local PostgreSQL 16 and creates the buildowl role/database (idempotent)
set -euo pipefail
cd "$(dirname "$0")/.."

DB_NAME="${BUILDOWL_DB_NAME:-buildowl}"
DB_USER="${BUILDOWL_DB_USER:-buildowl}"
DB_PASS="${BUILDOWL_DB_PASS:-buildowl}"   # local development only

echo "==> uv sync"
uv sync --quiet

echo "==> PostgreSQL"
if ! command -v pg_ctlcluster >/dev/null 2>&1; then
  echo "WARN: PostgreSQL not installed; database steps skipped" >&2
  exit 0
fi

PG_VER="$(ls /usr/lib/postgresql 2>/dev/null | sort -V | tail -1)"
if [ -z "$PG_VER" ]; then
  echo "WARN: no PostgreSQL version found; database steps skipped" >&2
  exit 0
fi
if ! pg_lsclusters -h | awk -v v="$PG_VER" '$1==v && $2=="main"' | grep -q .; then
  pg_createcluster "$PG_VER" main >/dev/null
fi
pg_ctlcluster "$PG_VER" main start 2>/dev/null || true

as_pg() { if [ "$(id -u)" = 0 ]; then su postgres -c "$*"; else sudo -u postgres $*; fi; }
as_pg "psql -qtAc \"SELECT 1 FROM pg_roles WHERE rolname='$DB_USER'\"" | grep -q 1 \
  || as_pg "psql -qc \"CREATE ROLE $DB_USER LOGIN CREATEDB PASSWORD '$DB_PASS'\""
as_pg "psql -qtAc \"SELECT 1 FROM pg_database WHERE datname='$DB_NAME'\"" | grep -q 1 \
  || as_pg "createdb -O $DB_USER $DB_NAME"

echo "PostgreSQL $PG_VER ready: postgresql+asyncpg://$DB_USER:***@localhost:5432/$DB_NAME"
echo "==> done"
