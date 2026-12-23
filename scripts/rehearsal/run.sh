#!/usr/bin/env bash
# Full dress rehearsal of the server documents (KURULUM.md, TASIMA.md) with real components and
# no real server: install over HTTPS, single sign-on, mail, file store, the e2e tests, upgrade,
# a failing upgrade that must roll back, and the move to another server.
#   bash scripts/rehearsal/run.sh local|s3
# Needs Docker, Playwright (see ci.yml), free ports 80/443/8025/8443/9000 and sudo. Runs in
# GitHub Actions (rehearsal.yml); works on copies, never on deploy/ of this checkout.
set -euo pipefail
export STORAGE="${1:-local}"
[[ "$STORAGE" =~ ^(local|s3)$ ]] || { echo "usage: run.sh local|s3" >&2; exit 2; }
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
export REHEARSAL_DIR="${REHEARSAL_DIR:-$(mktemp -d)}"
export CERTS="$REHEARSAL_DIR/certs"
export E2E_EMAIL=e2e@example.com E2E_APPROVER=e2e-onay@example.com E2E_DEPUTY=vekil@example.com
export E2E_PASSWORD="e2e-uzun-ve-guclu-parola" E2E_URL=https://buildowl.internal E2E_INSECURE_TLS=1
export E2E_MAILPIT=http://127.0.0.1:8025
OLD="$REHEARSAL_DIR/old" NEW="$REHEARSAL_DIR/new"
mkdir -p "$CERTS" "$OLD" "$NEW"

step() { echo; echo "=== $*"; }
fail() { echo "REHEARSAL FAILED: $*" >&2; exit 1; }
server() { (cd "$SERVER/deploy" && docker compose "$@"); }
use() { SERVER="$1"; export COMPOSE_PROJECT_NAME="buildowl-rehearsal-$(basename "$1")"; }
# `services` names its own project
services() { env -u COMPOSE_PROJECT_NAME docker compose \
  -f "$ROOT/scripts/rehearsal/compose.services.yml" --profile s3 "$@"; }

finish() {
  code=$?
  set +e
  if [ "$code" != 0 ]; then
    step "logs"
    sudo ss -ltnp | grep -E ':(80|443|8025|8443|9000) '
    services logs --tail 40
    for s in "$OLD" "$NEW"; do use "$s"; [ -f "$s/deploy/.env" ] && server logs --tail 60; done
  fi
  for s in "$OLD" "$NEW"; do use "$s"; [ -f "$s/deploy/.env" ] && server down -v --remove-orphans; done
  services down -v
  docker network rm buildowl-rehearsal
  exit "$code"
} 2>/dev/null
trap finish EXIT

for host in buildowl.internal kimlik.internal depo.internal; do
  grep -q " $host\$" /etc/hosts || echo "127.0.0.1 $host" | sudo tee -a /etc/hosts >/dev/null
done

step "company services (certificate authority, Keycloak, mail server, S3)"
openssl req -x509 -newkey rsa:2048 -nodes -days 2 -subj "/CN=Ornek Firma CA" \
  -addext "keyUsage=critical,keyCertSign,cRLSign" \
  -keyout "$CERTS/ca.key" -out "$CERTS/ca.crt" 2>/dev/null
openssl req -newkey rsa:2048 -nodes -subj "/CN=kimlik.internal" \
  -keyout "$CERTS/server.key" -out "$CERTS/server.csr" 2>/dev/null
openssl x509 -req -in "$CERTS/server.csr" -CA "$CERTS/ca.crt" -CAkey "$CERTS/ca.key" -days 2 \
  -out "$CERTS/server.crt" -extfile <(printf '%s\n' \
    "subjectAltName=DNS:kimlik.internal,DNS:posta.internal,DNS:depo.internal" \
    "authorityKeyIdentifier=keyid" "extendedKeyUsage=serverAuth") 2>/dev/null
chmod 755 "$CERTS"; chmod 644 "$CERTS"/*
docker network create buildowl-rehearsal >/dev/null
if [ "$STORAGE" = s3 ]; then services up -d; else services up -d id mail; fi

prepare() { # a server: the source of this checkout and its deploy/.env
  (cd "$ROOT" && git ls-files -z | tar --null -T - -c) | tar -x -C "$1"
  cp "$ROOT/scripts/rehearsal/override.yml" "$1/deploy/compose.override.yml"
  cat /etc/ssl/certs/ca-certificates.crt "$CERTS/ca.crt" >"$1/deploy/ca.pem"
  mkdir -p "$1/deploy/backups"
  sudo chown 10001 "$1/deploy/backups"
}
set_env() { sed -i "s|^$1=.*|$1=$2|" "$OLD/deploy/.env"; grep -q "^$1=$2\$" "$OLD/deploy/.env"; }

step "install (deploy/install.sh)"
prepare "$OLD"
use "$OLD"
cp "$OLD/deploy/.env.example" "$OLD/deploy/.env"
set_env BUILDOWL_SITE buildowl.internal
set_env BUILDOWL_VERSION prova-1
# only this address: GitHub's own machines may use port 443 on another loopback address
set_env BUILDOWL_HTTP_PORT 127.0.0.1:80
set_env BUILDOWL_HTTPS_PORT 127.0.0.1:443
set_env BUILDOWL_SECRET_KEY "$(openssl rand -hex 32)"
set_env BUILDOWL_DB_PASSWORD "$(openssl rand -hex 16)"
set_env BUILDOWL_PUBLIC_URL https://buildowl.internal
set_env BUILDOWL_OIDC_ISSUER https://kimlik.internal:8443/realms/ornek
set_env BUILDOWL_OIDC_CLIENT_ID buildowl
set_env BUILDOWL_OIDC_CLIENT_SECRET ornek-istemci-gizlisi
set_env BUILDOWL_OIDC_LABEL '"Örnek Kimlik"'
set_env BUILDOWL_SMTP_HOST posta.internal
set_env BUILDOWL_SMTP_USER buildowl
set_env BUILDOWL_SMTP_PASSWORD ornek-posta-parolasi
set_env BUILDOWL_SMTP_FROM buildowl@example.com
if [ "$STORAGE" = s3 ]; then
  set_env BUILDOWL_STORAGE s3
  set_env BUILDOWL_S3_BUCKET buildowl
  set_env BUILDOWL_S3_ENDPOINT https://depo.internal:9000
  set_env BUILDOWL_S3_REGION us-east-1
  set_env AWS_ACCESS_KEY_ID ornek-erisim
  set_env AWS_SECRET_ACCESS_KEY ornek-gizli-anahtar
fi
ADMIN_EMAIL="$E2E_EMAIL" ADMIN_NAME="E2E Kullanıcı" BUILDOWL_NEW_PASSWORD="$E2E_PASSWORD" \
  bash "$OLD/deploy/install.sh"
BUILDOWL_NEW_PASSWORD="$E2E_PASSWORD" server run --rm -e BUILDOWL_NEW_PASSWORD api \
  buildowl create-user --email "$E2E_APPROVER" --name "E2E Onaycı" --role admin
BUILDOWL_NEW_PASSWORD="$E2E_PASSWORD" server run --rm -e BUILDOWL_NEW_PASSWORD api \
  buildowl create-user --email "$E2E_DEPUTY" --name "E2E Vekil" --role viewer

wait_site() { # HTTPS with a valid certificate of Caddy's own authority
  server up -d --wait
  for _ in $(seq 60); do
    if server cp web:/data/caddy/pki/authorities/local/root.crt "$REHEARSAL_DIR/site-ca.crt" >/dev/null 2>&1 &&
      curl -fs --cacert "$REHEARSAL_DIR/site-ca.crt" "$E2E_URL/api/v1/health"; then
      echo
      sleep 10 # new containers change this machine's interfaces; Chromium drops requests then
      return
    fi
    sleep 1
  done
  fail "$E2E_URL is not reachable over HTTPS"
}
wait_url() {
  for _ in $(seq 120); do curl -fs --cacert "$CERTS/ca.crt" -o /dev/null "$1" && return; sleep 1; done
  fail "$1 is not reachable"
}
browser() { node --import "$ROOT/apps/web/e2e/csp-guard.mjs" "$1"; }
report() { server run --rm --no-deps api buildowl verify-restore --json "/backups/$1"; }
# money totals of a report; the audit log and sessions move on while the server runs
amounts() { python3 -c 'import json, sys; print(json.dumps(json.load(open(sys.argv[1]))["amounts"], sort_keys=True))' \
  "$SERVER/deploy/backups/$1"; }

wait_site
[ "$(curl -s -o /dev/null -w '%{http_code}' http://buildowl.internal/)" = 308 ] || fail "http does not redirect to https"
wait_url https://kimlik.internal:8443/realms/ornek/.well-known/openid-configuration

step "end-to-end tests on the installed server"
for test in "$ROOT"/apps/web/e2e/*.e2e.mjs; do
  case "$test" in *assistant* | *sso*) continue ;; esac # need the fake providers of e2e.sh
  echo "# $(basename "$test")"
  browser "$test"
done
browser "$ROOT/scripts/rehearsal/browser.mjs"

step "mail"
python3 - <<'PY'
import json, time, urllib.request
for _ in range(30):
    box = json.load(urllib.request.urlopen("http://127.0.0.1:8025/api/v1/messages?limit=200"))
    if box["total"]:
        break
    time.sleep(1)
subjects = {m["Subject"] for m in box["messages"]}
to = {a["Address"] for m in box["messages"] for a in m["To"]}
print(f"{box['total']} messages to {sorted(to)}: {sorted(subjects)[:4]}")
assert box["total"] and all(s.startswith("BuildOwl: ") for s in subjects), "no notification mail"
people = {"e2e@example.com", "e2e-onay@example.com", "e2e-hesap@example.com", "vekil@example.com"}
assert to == people, to
PY

step "backup and server checks"
server run --rm --no-deps backup "buildowl backup --dir /backups"
server exec -T api buildowl ops-check

step "upgrade prova-1 -> prova-2"
report before.json
bash "$OLD/deploy/upgrade.sh" prova-2
report after.json
[ "$(amounts before.json)" = "$(amounts after.json)" ] || fail "money totals changed in the upgrade"

step "a release whose migration destroys data and fails must roll back"
docker build -t buildowl-api:bozuk - <<'DOCKER'
FROM buildowl-api:prova-2
USER root
RUN mv /app/.venv/bin/buildowl /app/.venv/bin/buildowl.real
COPY --chmod=755 <<'SH' /app/.venv/bin/buildowl
#!/bin/sh
if [ "$1" != migrate ]; then exec python /app/.venv/bin/buildowl.real "$@"; fi
python - <<'PY'
import asyncio, os, asyncpg
async def main():
    db = await asyncpg.connect(os.environ["BUILDOWL_DATABASE_URL"].replace("+asyncpg", ""))
    await db.execute("DROP TABLE contract_claim CASCADE")
asyncio.run(main())
PY
echo "claims dropped, migration fails" >&2
exit 1
SH
USER buildowl
DOCKER
docker tag buildowl-web:prova-2 buildowl-web:bozuk
if SKIP_BUILD=1 bash "$OLD/deploy/upgrade.sh" bozuk; then fail "the broken release was accepted"; fi
grep -qx BUILDOWL_VERSION=prova-2 "$OLD/deploy/.env" || fail "deploy/.env does not name the previous release"
wait_site
report rolled-back.json
[ "$(amounts before.json)" = "$(amounts rolled-back.json)" ] || fail "money totals changed in the rollback"
browser "$ROOT/scripts/rehearsal/browser.mjs"

step "move to another server (docs/TASIMA.md)"
server stop web api ops
report eski-rapor.json
out="$(server run --rm --no-deps backup "buildowl backup --dir /backups")"
echo "$out"
backup="$(sed -n 's/^backup verified: //p' <<<"$out" | tail -n 1)"
[ -n "$backup" ] || fail "no backup path"
prepare "$NEW"
sudo cp -a "$OLD/deploy/backups/$(basename "$backup")" "$OLD/deploy/backups/eski-rapor.json" "$NEW/deploy/backups/"
cp "$OLD/deploy/.env" "$NEW/deploy/.env"
server down # the ports are needed here; its data stays

use "$NEW"
server up -d --wait db
server run --rm --no-deps api buildowl restore "$backup"
server run --rm --no-deps api buildowl verify-restore --against "$backup" --compare /backups/eski-rapor.json
wait_site
browser "$ROOT/scripts/rehearsal/browser.mjs"

step "REHEARSAL OK ($STORAGE)"
