#!/usr/bin/env bash
# Installs kindly on this device:   bash install.sh
#
# It asks a few questions, writes the settings (.env), fetches the finished images and starts kindly. At the
# end it prints the link with which you create the first administration account. Run it again at any time:
# it keeps what is there and never deletes data.
#
# Without questions (an assistant installs; see install/AGENT.md):  KINDLY_LANG, KINDLY_MODE=home|domain,
# KINDLY_HOST, KINDLY_ADMIN_EMAIL, KINDLY_MAIL_MODE=smtp|inbox (+ KINDLY_SMTP_HOST, _PORT, _USER, _FROM; the
# password through install/mail.sh afterwards, or KINDLY_SMTP_PASSWORD_FILE), KINDLY_INSTALL_VERSION,
# KINDLY_SECRETS=hide (the backup password is not printed, only where it lies).
# From the source instead of finished images:  bash install.sh --build   (inside an unpacked copy of kindly)
set -euo pipefail

build=false
for option in "$@"; do
  case "$option" in
    --build) build=true ;;
    *) echo "unknown option $option" >&2; exit 2 ;;
  esac
done

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
if [ -f "$here/lib.sh" ] && [ -f "$here/../compose.yaml" ]; then
  KINDLY_HOME=${KINDLY_HOME:-$(cd "$here/.." && pwd)}      # inside a copy of kindly
else
  KINDLY_HOME=${KINDLY_HOME:-$HOME/kindly}                  # downloaded alone
fi
export KINDLY_HOME
REPO=${KINDLY_REPO:-benstockhecke/kindly}
mkdir -p "$KINDLY_HOME"

if [ -z "${KINDLY_LANG:-}" ] && [ ! -f "$KINDLY_HOME/.env" ] && [ -t 0 ]; then
  printf 'Sprache / Language:  1) Deutsch   2) English   [1]: '
  read -r answer
  if [ "${answer:-1}" = 2 ]; then KINDLY_LANG=en; else KINDLY_LANG=de; fi
fi
export KINDLY_LANG=${KINDLY_LANG:-}

if [ ! -f "$KINDLY_HOME/install/lib.sh" ]; then
  # downloaded alone: fetch the files of the version first
  command -v curl >/dev/null 2>&1 || { echo "curl is missing / curl fehlt" >&2; exit 1; }
  version=${KINDLY_INSTALL_VERSION:-$(curl -fsSL "https://api.github.com/repos/$REPO/releases/latest" | sed -n 's/.*"tag_name": *"\([^"]*\)".*/\1/p' | head -1)}
  [ -n "$version" ] || { echo "no released version found / keine veröffentlichte Version gefunden" >&2; exit 1; }
  work=$(mktemp -d)
  curl -fsSL "https://github.com/$REPO/archive/refs/tags/$version.tar.gz" | tar -xz -C "$work" --strip-components=1
  cp "$work/compose.yaml" "$work/compose.release.yaml" "$KINDLY_HOME/"
  mkdir -p "$KINDLY_HOME/install"
  cp "$work"/install/*.sh "$KINDLY_HOME/install/"
  chmod +x "$KINDLY_HOME"/install/*.sh
  rm -rf "$work"
  KINDLY_INSTALL_VERSION=$version
fi
# shellcheck source=lib.sh
source "$KINDLY_HOME/install/lib.sh"
lang=${KINDLY_LANG:-$lang}; lang=${lang:-en}

ask() {  # ask <variable> <german> <english> [default]
  local name=$1 default=${4:-} answer
  if [ -n "${!name:-}" ]; then return; fi
  if [ ! -t 0 ]; then  # nobody to ask: an assistant has to say it beforehand
    if [ -n "$default" ]; then printf -v "$name" '%s' "$default"; return; fi
    fail "Die Angabe $name fehlt (ohne Terminal kann ich nicht fragen)." "The setting $name is missing (without a terminal I cannot ask)."
  fi
  while true; do
    say "$2" "$3"
    if [ -n "$default" ]; then printf '  [%s]: ' "$default"; else printf '  : '; fi
    read -r answer
    answer=${answer:-$default}
    if [ -n "$answer" ]; then printf -v "$name" '%s' "$answer"; return; fi
  done
}

step "Voraussetzungen" "Requirements"
[ "$(uname -s)" = Linux ] || fail "Dieses Skript läuft nur unter Linux." "This script runs on Linux only."
need_docker
need curl "Installiere das Paket curl." "Install the package curl."
need gpg "Installiere das Paket gnupg (für die verschlüsselte Sicherung)." "Install the package gnupg (for the encrypted backup)."
memory=$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo)
if [ "$memory" -lt 1800 ]; then
  say "Hinweis: Dieses Gerät hat nur $memory MB Arbeitsspeicher. kindly braucht etwa 2 GB; es kann langsam werden." \
      "Note: this device has only $memory MB of memory. kindly needs about 2 GB; it may be slow."
fi
free=$(df -Pm "$KINDLY_HOME" | awk 'NR==2 {print $4}')
if [ "$free" -lt 8000 ]; then
  say "Hinweis: Auf dem Datenträger sind nur $free MB frei. Empfohlen sind 10 GB." \
      "Note: only $free MB are free on the disk. 10 GB are recommended."
fi
say "In Ordnung." "Fine."

if [ -f "$envfile" ] && [ -n "$(setting KINDLY_HOSTS)" ]; then
  step "Vorhandene Einstellungen (.env) bleiben" "Existing settings (.env) are kept"
else
  step "Wie soll kindly erreichbar sein?" "How shall kindly be reachable?"
  if [ -z "${KINDLY_MODE:-}" ] && [ ! -t 0 ]; then
    fail "Die Angabe KINDLY_MODE fehlt (home oder domain)." "The setting KINDLY_MODE is missing (home or domain)."
  fi
  if [ -z "${KINDLY_MODE:-}" ]; then
    say "  1) Nur zu Hause: von Geräten in deinem Heimnetz" "  1) At home only: from devices in your home network"
    say "  2) Im Internet: mit einer eigenen Domain (z. B. kindly.beispiel.de)" "  2) On the internet: with a domain of your own (e.g. kindly.example.org)"
    printf '  [1]: '
    read -r answer
    if [ "${answer:-1}" = 2 ]; then KINDLY_MODE=domain; else KINDLY_MODE=home; fi
  fi
  if [ "$KINDLY_MODE" = domain ]; then
    ask KINDLY_HOST "Deine Domain (sie muss schon auf dieses Gerät zeigen):" "Your domain (it must already point to this device):"
    # Before anything is fetched: a domain that points nowhere gets no certificate.
    points=$(getent ahostsv4 "$KINDLY_HOST" 2>/dev/null | awk '{print $1; exit}')
    [ -n "$points" ] || fail \
      "Die Domain $KINDLY_HOST zeigt noch nirgendwohin. Lege bei deinem Domain-Anbieter einen A-Eintrag auf die Adresse dieses Servers an und warte, bis er gilt (meist Minuten, selten Stunden)." \
      "The domain $KINDLY_HOST points nowhere yet. Create an A record to this server's address at your domain provider and wait until it is in effect (mostly minutes, rarely hours)."
    if ! grep -qw "$points" <<< "$(ip -o -4 addr show 2>/dev/null)"; then
      say "Hinweis: $KINDLY_HOST zeigt auf $points; dieses Gerät hat diese Adresse nicht selbst. Stimmt der Eintrag?" \
          "Note: $KINDLY_HOST points to $points; this device does not hold that address itself. Is the record right?"
    fi
    tls=acme; hosts=$KINDLY_HOST; passkeys=true; hsts=31536000
  else
    address=$(hostname -I 2>/dev/null | awk '{print $1}')
    ask KINDLY_HOST "Die Adresse dieses Geräts im Heimnetz:" "The address of this device in your home network:" "$address"
    tls=internal; hosts=$KINDLY_HOST; passkeys=false; hsts=0
  fi
  ask KINDLY_ADMIN_EMAIL "Deine Mailadresse (für das erste Verwaltungskonto):" "Your email address (for the first administration account):"

  step "Wie verschickt kindly Mails?" "How does kindly send mail?"
  say "kindly schickt Einladungen und Links zum Zurücksetzen eines Passworts per Mail." \
      "kindly sends invitations and links to reset a password by mail."
  if [ -z "${KINDLY_MAIL_MODE:-}" ] && [ ! -t 0 ]; then KINDLY_MAIL_MODE=smtp; fi
  if [ -z "${KINDLY_MAIL_MODE:-}" ]; then
    say "  1) Über ein Postfach, das du schon hast (empfohlen)" "  1) Through a mailbox you already have (recommended)"
    if [ "$KINDLY_MODE" = home ]; then
      say "  2) Gar nicht nach außen: Die Mails landen in einem Postfach in kindly selbst." \
          "  2) Not to the outside at all: the mails land in an inbox inside kindly itself."
      say "     Achtung: Jedes Gerät in deinem Heimnetz kann dieses Postfach öffnen." \
          "     Careful: every device in your home network can open this inbox."
    fi
    printf '  [1]: '
    read -r answer
    if [ "${answer:-1}" = 2 ] && [ "$KINDLY_MODE" = home ]; then KINDLY_MAIL_MODE=inbox; else KINDLY_MAIL_MODE=smtp; fi
  fi
  [ "$KINDLY_MAIL_MODE" = inbox ] && [ "$KINDLY_MODE" != home ] && fail \
    "Das Postfach in kindly gibt es nur für den Betrieb zu Hause." "The inbox inside kindly exists only for use at home."

  umask 077
  : > "$envfile"
  put KINDLY_LANG "$lang"
  put COMPOSE_FILE "compose.yaml:compose.release.yaml"
  put COMPOSE_PROJECT_NAME kindly
  put KINDLY_ENV production
  put KINDLY_REGISTRY "${KINDLY_REGISTRY:-ghcr.io/benstockhecke}"
  put KINDLY_HOSTS "$hosts"
  put KINDLY_DEFAULT_SNI "$KINDLY_HOST"
  put KINDLY_TLS "$tls"
  put KINDLY_HSTS_SECONDS "$hsts"
  put KINDLY_WEBAUTHN "$passkeys"
  put KINDLY_BACKUP_MAX_HOURS 26
  put KINDLY_BACKUP_KEEP_COUNT 7
  if [ "$KINDLY_MAIL_MODE" = inbox ]; then
    network=$(ip -o -4 addr show scope global 2>/dev/null | awk '{print $4}' | head -1)
    put COMPOSE_PROFILES mailpit
    put KINDLY_MAIL mailpit
    put KINDLY_MAILPIT_FROM "${network:-127.0.0.1/32}"
    put KINDLY_FROM_EMAIL "kindly <kindly@$(hostname).invalid>"
  else
    ask KINDLY_SMTP_HOST "Mailserver für den Versand (SMTP), z. B. smtp.beispiel.de:" "Mail server for sending (SMTP), e.g. smtp.example.org:"
    ask KINDLY_SMTP_PORT "Port:" "Port:" 587
    ask KINDLY_SMTP_USER "Benutzername des Postfachs:" "User name of the mailbox:"
    # Asked only of a person at a terminal. Without one (an assistant installs): install/mail.sh afterwards.
    if [ -z "${KINDLY_SMTP_PASSWORD:-}" ] && [ -z "${KINDLY_SMTP_PASSWORD_FILE:-}" ] && [ -t 0 ]; then
      say "Passwort des Postfachs (wird nicht angezeigt):" "Password of the mailbox (not shown):"
      printf '  : '
      read -rs KINDLY_SMTP_PASSWORD
      printf '\n'
    fi
    ask KINDLY_SMTP_FROM "Absenderadresse:" "Sender address:" "$KINDLY_SMTP_USER"
    put COMPOSE_PROFILES ""
    put KINDLY_MAIL smtp
    put KINDLY_EMAIL_HOST "$KINDLY_SMTP_HOST"
    put KINDLY_EMAIL_PORT "$KINDLY_SMTP_PORT"
    if [ "$KINDLY_SMTP_PORT" = 465 ]; then put KINDLY_EMAIL_SECURITY tls; else put KINDLY_EMAIL_SECURITY starttls; fi
    put KINDLY_EMAIL_USER "$KINDLY_SMTP_USER"
    put KINDLY_FROM_EMAIL "kindly <$KINDLY_SMTP_FROM>"
  fi
  put KINDLY_ADMIN_EMAIL "$KINDLY_ADMIN_EMAIL"
fi

if $build; then
  step "Images aus dem Quelltext bauen (dauert einige Minuten)" "Building the images from the source (takes some minutes)"
  version=$(sed -n 's/.*"version": "\(v[0-9.]*\)".*/\1/p' "$KINDLY_HOME/src/home/news.py" | head -1)
  [ -n "$version" ] || fail "Im Quelltext steht keine Version." "The source names no version."
  put KINDLY_REGISTRY kindly-local
  retry docker build -q --build-arg INSTALL_DEV=false -f "$KINDLY_HOME/docker/web/Dockerfile" -t "kindly-local/kindly-web:$version" "$KINDLY_HOME"
  retry docker build -q -t "kindly-local/kindly-db:$version" "$KINDLY_HOME/docker/db"
  retry docker build -q -t "kindly-local/kindly-caddy:$version" "$KINDLY_HOME/docker/caddy"
  put KINDLY_VERSION "$version"
else
  version=${KINDLY_INSTALL_VERSION:-$(setting KINDLY_VERSION)}
  [ -n "$version" ] || version=$(latest_version)
  [ -n "$version" ] || fail "Ich finde keine veröffentlichte Version." "I find no released version."
  put KINDLY_VERSION "$version"
  step "Images laden (Version $version)" "Fetching the images (version $version)"
  retry dc pull -q
fi

if [ ! -s "$KINDLY_HOME/backup-password" ]; then
  umask 077
  head -c 24 /dev/urandom | base64 | tr -d '/+=' | cut -c1-24 > "$KINDLY_HOME/backup-password"
  new_password=true
fi

step "kindly starten (beim ersten Mal etwa zwei Minuten)" "Starting kindly (about two minutes the first time)"
start_stack || fail \
  "kindly antwortet nicht. Sieh nach mit: docker compose logs web   (im Ordner $KINDLY_HOME)" \
  "kindly does not answer. Look with: docker compose logs web   (in the folder $KINDLY_HOME)"

# The mail password is a secret: into kindly's own secrets, never into .env.
if [ -z "${KINDLY_SMTP_PASSWORD:-}" ] && [ -n "${KINDLY_SMTP_PASSWORD_FILE:-}" ]; then
  KINDLY_SMTP_PASSWORD=$(head -n 1 "$KINDLY_SMTP_PASSWORD_FILE")
fi
if [ -n "${KINDLY_SMTP_PASSWORD:-}" ]; then
  printf '%s' "$KINDLY_SMTP_PASSWORD" | store_mail_password
fi

# A first backup at once: it proves that backing up works here, and the administration starts without a warning.
"$KINDLY_HOME/install/backup.sh" >/dev/null 2>&1 || say \
  "Hinweis: Die erste Sicherung ist nicht gelungen. Versuche es mit: $KINDLY_HOME/install/backup.sh" \
  "Note: the first backup did not work. Try: $KINDLY_HOME/install/backup.sh"

# A backup every night, if this user has a crontab.
if command -v crontab >/dev/null 2>&1 && ! grep -q "$KINDLY_HOME/install/backup.sh" <<< "$(crontab -l 2>/dev/null)"; then
  ( crontab -l 2>/dev/null; echo "15 3 * * * $KINDLY_HOME/install/backup.sh >> $KINDLY_HOME/backup.log 2>&1" ) | crontab - \
    && nightly=true
fi

address="https://$(setting KINDLY_HOSTS | cut -d, -f1)"
printf '\n============================================================\n'
say "kindly läuft: $address" "kindly is running: $address"
if [ "$(setting KINDLY_TLS)" = internal ]; then
  say "Dein Browser warnt beim ersten Aufruf vor dem Zertifikat. Das ist zu Hause normal; die Anleitung erklärt es." \
      "Your browser warns about the certificate at the first visit. At home that is normal; the guide explains it."
fi
email=$(setting KINDLY_ADMIN_EMAIL)
if [ -n "$email" ]; then
  printf '\n'
  say "So legst du dein Verwaltungskonto an (der Link gilt einen Tag und einmal):" \
      "This is how you create your administration account (the link is valid for one day and works once):"
  "$KINDLY_HOME/install/admin-link.sh" "$email" 2>/dev/null | tail -1 || say \
    "Es gibt schon ein Verwaltungskonto. Neue legst du in der Verwaltung an." \
    "An administration account exists already. Create further ones in the administration."
fi
if [ "$(setting KINDLY_MAIL)" = smtp ] && ! dc exec -T web test -s /run/secrets/kindly/email_password 2>/dev/null; then
  printf '\n'
  say "NOCH OFFEN: Das Passwort des Postfachs fehlt. Gib es selbst ein mit: $KINDLY_HOME/install/mail.sh" \
      "STILL OPEN: the password of the mailbox is missing. Enter it yourself with: $KINDLY_HOME/install/mail.sh"
fi
if [ "${new_password:-false}" = true ] && [ "${KINDLY_SECRETS:-show}" = hide ]; then
  printf '\n'
  say "SICHERUNGSPASSWORT: steht in der Datei $KINDLY_HOME/backup-password. Lies es selbst und schreibe es auf; ohne es lässt sich keine Sicherung zurückspielen." \
      "BACKUP PASSWORD: it is in the file $KINDLY_HOME/backup-password. Read it yourself and write it down; without it no backup can be restored."
elif [ "${new_password:-false}" = true ]; then
  printf '\n'
  say "SICHERUNGSPASSWORT – schreibe es auf und bewahre es getrennt von diesem Gerät auf:" \
      "BACKUP PASSWORD – write it down and keep it apart from this device:"
  printf '    %s\n' "$(cat "$KINDLY_HOME/backup-password")"
  say "Ohne dieses Passwort lässt sich keine Sicherung zurückspielen." "Without this password no backup can be restored."
fi
printf '\n'
if [ "${nightly:-false}" = true ]; then
  say "Jede Nacht um 3:15 Uhr entsteht eine Sicherung in $KINDLY_HOME/backups." \
      "Every night at 3:15 a backup is written to $KINDLY_HOME/backups."
else
  say "Sicherung von Hand: $KINDLY_HOME/install/backup.sh" "Backup by hand: $KINDLY_HOME/install/backup.sh"
fi
say "Aktualisieren: $KINDLY_HOME/install/update.sh" "Updating: $KINDLY_HOME/install/update.sh"
printf '============================================================\n'
