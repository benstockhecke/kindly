# shellcheck shell=bash disable=SC1111  # the German texts use German quotation marks
# Shared by the scripts in install/; sourced, not run.
# The installation lives in one directory (KINDLY_HOME, default: the parent of install/): compose files,
# the settings in .env, the backups. Nothing in here is specific to one host.
set -euo pipefail

KINDLY_HOME=${KINDLY_HOME:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}
REPO=${KINDLY_REPO:-benstockhecke/kindly}
envfile="$KINDLY_HOME/.env"

# Two languages, chosen once (KINDLY_LANG=de|en, kept in .env).
lang=${KINDLY_LANG:-}
if [ -z "$lang" ] && [ -f "$envfile" ]; then lang=$(grep -E '^KINDLY_LANG=' "$envfile" | tail -1 | cut -d= -f2- || true); fi
say() { if [ "${lang:-en}" = de ]; then printf '%s\n' "$1"; else printf '%s\n' "$2"; fi; }
fail() { say "FEHLER: $1" "ERROR: $2" >&2; exit 1; }
step() { printf '\n== '; say "$1" "$2"; }

# A setting from .env. Env files are not sourced: values like "kindly <a@b>" are no shell.
setting() { grep -E "^$1=" "$envfile" 2>/dev/null | tail -1 | cut -d= -f2- || true; }
# Sets or replaces a line NAME=value in .env.
put() {
  local name=$1 value=$2 tmp
  tmp=$(mktemp)
  grep -vE "^$name=" "$envfile" > "$tmp" 2>/dev/null || true
  printf '%s=%s\n' "$name" "$value" >> "$tmp"
  cat "$tmp" > "$envfile"
  rm -f "$tmp"
}

dc() { (cd "$KINDLY_HOME" && docker compose --progress quiet --env-file "$envfile" "$@"); }

# Fetching from the network can fail for a moment: three attempts before giving up.
retry() {
  local attempt
  for attempt in 1 2 3; do
    "$@" && return 0
    [ "$attempt" = 3 ] || sleep 10
  done
  return 1
}

need() { command -v "$1" >/dev/null 2>&1 || fail "Das Programm „$1“ fehlt. $2" "The program '$1' is missing. $3"; }

# Docker and its compose plugin, usable by this user.
need_docker() {
  need docker "Installiere Docker: https://docs.docker.com/engine/install/" "Install Docker: https://docs.docker.com/engine/install/"
  docker compose version >/dev/null 2>&1 || fail \
    "Docker ist da, aber „docker compose“ fehlt. Installiere das Paket docker-compose-plugin." \
    "Docker is there, but 'docker compose' is missing. Install the package docker-compose-plugin."
  docker info >/dev/null 2>&1 || fail \
    "Docker läuft nicht, oder dieser Benutzer darf es nicht benutzen. Hilfe: docs/install, Abschnitt „Wenn etwas nicht klappt“." \
    "Docker is not running, or this user may not use it. Help: docs/install, section 'When something does not work'."
}

# Waits until the sign-in page answers; kindly starts only after it has prepared its database.
wait_until_up() {
  local host status
  host=$(setting KINDLY_HOSTS | cut -d, -f1 | tr -d ' ')
  status=$(dc exec -T web python -c "
import time, urllib.request
r = urllib.request.Request('http://localhost:8000/accounts/login/', headers={'Host': '$host', 'X-Forwarded-Proto': 'https'})
for attempt in range(90):
    try:
        print(urllib.request.urlopen(r, timeout=20).status)
        break
    except OSError:
        time.sleep(2)
else:
    print('no answer')" 2>/dev/null || echo "no answer")
  [ "$status" = 200 ]
}

# One try: does the sign-in page answer inside?
wait_once() {
  local host
  host=$(setting KINDLY_HOSTS | cut -d, -f1 | tr -d ' ')
  dc exec -T web python -c "
import urllib.request
r = urllib.request.Request('http://localhost:8000/accounts/login/', headers={'Host': '$host', 'X-Forwarded-Proto': 'https'})
raise SystemExit(0 if urllib.request.urlopen(r, timeout=20).status == 200 else 1)" >/dev/null 2>&1
}

# The password of the mailbox, from standard input, into kindly's own secrets: never into .env, never on a
# command line. The services that send mail start again with it.
store_mail_password() {
  local d
  local password
  password=$(cat)
  for d in web migrate; do
    printf '%s' "$password" | dc run --rm --no-deps -T --user 0 --entrypoint sh secrets-init -c \
      "umask 077; cat > /run/kindly-secrets/$d/email_password; chown 10001:10001 /run/kindly-secrets/$d/email_password; chmod 400 /run/kindly-secrets/$d/email_password"
  done
  dc up -d --wait --force-recreate --no-deps web housekeeping >/dev/null
  wait_until_up || true
}

# Starts the stack of the version in .env and brings the database roles up to date (idempotent).
start_stack() {
  retry dc up -d --wait --remove-orphans
  dc exec -T db psql -U postgres -q -v ON_ERROR_STOP=1 -f /kindly/roles.sql
  dc exec -T db psql -U postgres -q -c 'ALTER ROLE kindly_owner NOCREATEDB'
  wait_until_up
}

# The newest released version, asked from GitHub.
latest_version() {
  curl -fsSL "https://api.github.com/repos/$REPO/releases/latest" | sed -n 's/.*"tag_name": *"\([^"]*\)".*/\1/p' | head -1
}

# Puts the files of one version into KINDLY_HOME: the two compose files and install/.
fetch_files() {
  local version=$1 work
  work=$(mktemp -d)
  curl -fsSL "https://github.com/$REPO/archive/refs/tags/$version.tar.gz" | tar -xz -C "$work" --strip-components=1
  cp "$work/compose.yaml" "$work/compose.release.yaml" "$KINDLY_HOME/"
  mkdir -p "$KINDLY_HOME/install"
  # Each script under a new name first, then moved over: update.sh is running while its own file is replaced, and
  # bash reads a script piece by piece from the file it opened.
  local script name
  for script in "$work"/install/*.sh; do
    name=$(basename "$script")
    cp "$script" "$KINDLY_HOME/install/.$name.new"
    chmod +x "$KINDLY_HOME/install/.$name.new"
    mv -f "$KINDLY_HOME/install/.$name.new" "$KINDLY_HOME/install/$name"
  done
  rm -rf "$work"
}
