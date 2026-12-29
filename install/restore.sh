#!/usr/bin/env bash
# Restores a backup into an EMPTY installation:   install/restore.sh backups/<time>
# For a new device after a loss, and to go back after an update that failed. It refuses to run while this
# installation still has a database, so it never overwrites data. To empty it on purpose:
#   docker compose down -v      (in the directory of the installation; this DELETES all data of kindly here)
# Order: the keys first (the database roles are made from them), then the databases, then everything starts.
source "$(dirname "$0")/lib.sh"
need_docker
need gpg "Installiere das Paket gnupg." "Install the package gnupg."

backup=${1:?usage: install/restore.sh <backup directory>}
[ -f "$backup/complete" ] || fail "$backup ist keine vollständige Sicherung." "$backup is not a complete backup."
secret="$KINDLY_HOME/backup-password"
[ -s "$secret" ] || fail \
  "Die Datei backup-password fehlt. Lege sie mit dem Sicherungspasswort an, das du dir notiert hast." \
  "The file backup-password is missing. Create it with the backup password you wrote down."

project=$(setting COMPOSE_PROJECT_NAME); project=${project:-kindly}
if docker volume inspect "${project}_pgdata" >/dev/null 2>&1; then
  fail "Diese Installation hat noch eine Datenbank. Ich überschreibe sie nicht (siehe Kopf dieser Datei)." \
       "This installation still has a database. I will not overwrite it (see the head of this file)."
fi
# The version the backup was made with: the data fit to it.
put KINDLY_VERSION "$(cat "$backup/complete")"

decrypt() { gpg --batch --quiet --no-tty --pinentry-mode loopback --passphrase-file "$secret" --decrypt "$backup/$1"; }
step "Schlüssel" "Keys"
decrypt secrets.tar.gpg | dc run --rm --no-deps -T --user 0 --entrypoint tar secrets-init --numeric-owner -C /run/kindly-secrets -xpf -
step "Datenbanken" "Databases"
dc up -d --wait db
for db in accounts data; do
  decrypt "$db.dump.gpg" | dc exec -T db pg_restore -U postgres --exit-on-error -d "kindly_$db"
done
step "Start" "Starting"
start_stack || fail "kindly antwortet nach der Wiederherstellung nicht." "kindly does not answer after the restore."
say "Wiederhergestellt: $backup (Version $(cat "$backup/complete"))." "Restored: $backup (version $(cat "$backup/complete"))."
