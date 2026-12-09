#!/usr/bin/env bash
# First installation; safe to run again (migrate and seed are idempotent).
#   cp deploy/.env.example deploy/.env   # fill in
#   ADMIN_EMAIL=you@example.com bash deploy/install.sh
# The first admin's password is asked interactively (or BUILDOWL_NEW_PASSWORD is used).
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -f .env ]; then
  echo "deploy/.env missing: copy deploy/.env.example and fill it in" >&2
  exit 1
fi
compose() { docker compose -f compose.yml "$@"; }

compose build
# backups are written by the image's user (uid 10001)
backup_dir="$(sed -n 's/^BUILDOWL_BACKUP_DIR=//p' .env | tail -n 1)"
backup_dir="${backup_dir:-./backups}"
mkdir -p "$backup_dir"
chown 10001 "$backup_dir" 2>/dev/null || echo "run: sudo chown 10001 $backup_dir" >&2
compose up -d --wait db
compose run --rm --no-deps api buildowl migrate
compose run --rm --no-deps api buildowl seed
if [ -n "${ADMIN_EMAIL:-}" ]; then
  compose run --rm --no-deps -e BUILDOWL_NEW_PASSWORD api \
    buildowl create-user --email "$ADMIN_EMAIL" --name "${ADMIN_NAME:-Yönetici}" --role admin \
    || echo "admin not created (already exists?)"
fi
compose up -d
compose ps
echo "BuildOwl is up: ${BUILDOWL_SITE:-see BUILDOWL_SITE in deploy/.env}"
