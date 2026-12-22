#!/usr/bin/env bash
# Upgrade to another release; on failure go back to the previous images and the backup.
#   git fetch --tags && git checkout v<version>     # the source of the new release
#   bash deploy/upgrade.sh <version>
# Steps: stop the app → verified backup (previous image) → build buildowl-*:<version> →
# migrate → seed → start → health must report <version>. If migrate, seed, start or health fails:
# previous version in deploy/.env, empty database restored from the backup, previous images
# started. No down-migrations (D-102). SKIP_BUILD=1 uses images already tagged <version>.
set -euo pipefail
cd "$(dirname "$0")"

NEW="${1:-}"
if ! [[ "$NEW" =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]]; then
  echo "usage: deploy/upgrade.sh <version>   (letters, digits, . _ -)" >&2
  exit 2
fi
if [ ! -f .env ]; then
  echo "deploy/.env missing: run deploy/install.sh first" >&2
  exit 1
fi
PREV="$(sed -n 's/^BUILDOWL_VERSION=//p' .env | tail -n 1)"
PREV="${PREV:-dev}"
if [ "$NEW" = "$PREV" ]; then
  echo "already at $NEW"
  exit 0
fi
WAIT="${UPGRADE_WAIT:-180}"

# compose with an explicit version (overrides deploy/.env and the caller's environment)
at() { local v="$1"; shift; BUILDOWL_VERSION="$v" docker compose -f compose.yml "$@"; }
set_version() {
  if grep -q '^BUILDOWL_VERSION=' .env; then
    sed -i "s/^BUILDOWL_VERSION=.*/BUILDOWL_VERSION=$1/" .env
  else
    echo "BUILDOWL_VERSION=$1" >>.env
  fi
}
health_version() {
  at "$1" exec -T api python -c "import json, urllib.request; \
print(json.load(urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=5))['version'])"
}

echo "== upgrade $PREV -> $NEW"
if [ "${SKIP_BUILD:-0}" != 1 ]; then
  at "$NEW" build api web
fi
docker image inspect "buildowl-api:$NEW" "buildowl-web:$NEW" >/dev/null

echo "== backup (version $PREV)"
at "$PREV" up -d --wait db
at "$PREV" stop web backup ops api
if ! out="$(at "$PREV" run --rm --no-deps api buildowl backup --dir /backups)"; then
  echo "$out"
  echo "backup failed: nothing changed, starting $PREV again" >&2
  at "$PREV" up -d
  exit 1
fi
echo "$out"
BACKUP="$(sed -n 's/^backup verified: //p' <<<"$out" | tail -n 1)"
if [ -z "$BACKUP" ]; then
  echo "backup path not reported: nothing changed, starting $PREV again" >&2
  at "$PREV" up -d
  exit 1
fi

rollback() {
  echo "== FAILED: $1; rolling back to $PREV from $BACKUP" >&2
  set_version "$PREV"
  at "$NEW" stop web backup ops api || true
  at "$PREV" exec -T db psql -v ON_ERROR_STOP=1 -U buildowl -d postgres \
    -c "DROP DATABASE IF EXISTS buildowl WITH (FORCE)" \
    -c "CREATE DATABASE buildowl OWNER buildowl"
  at "$PREV" run --rm --no-deps api buildowl restore "$BACKUP"
  at "$PREV" up -d --wait --wait-timeout "$WAIT"
  echo "rolled back: running $PREV (health: $(health_version "$PREV"))" >&2
  exit 1
}

echo "== migrate (version $NEW)"
set_version "$NEW"
at "$NEW" run --rm --no-deps api buildowl migrate || rollback "migrate"
# Idempotent: grants permissions of new modules/core features to the default roles.
at "$NEW" run --rm --no-deps api buildowl seed || rollback "seed"
echo "== start (version $NEW)"
at "$NEW" up -d --wait --wait-timeout "$WAIT" || rollback "start"
got="$(health_version "$NEW")" || rollback "health check"
[ "$got" = "$NEW" ] || rollback "health reports version '$got'"
echo "upgraded: $PREV -> $NEW (backup: $BACKUP)"
