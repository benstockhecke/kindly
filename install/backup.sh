#!/usr/bin/env bash
# Encrypted backup of this installation:   install/backup.sh
# Writes backups/<time>/ with both databases and the keys kindly made for itself (without them the encrypted
# notes and the stored sign-ins of data sources in the databases cannot be read). Everything is encrypted with
# the backup password (file backup-password, shown once by install.sh) on the way out of the containers;
# nothing lands on disk unencrypted. Copy the directory "backups" to another device regularly: a backup that
# lies only on this device is lost together with it.
source "$(dirname "$0")/lib.sh"
need_docker
need gpg "Installiere das Paket gnupg." "Install the package gnupg."

secret="$KINDLY_HOME/backup-password"
[ -s "$secret" ] || fail "Die Datei backup-password fehlt." "The file backup-password is missing."
dir="$KINDLY_HOME/backups"
keep=$(setting KINDLY_BACKUP_KEEP_COUNT); keep=${keep:-7}
version=$(setting KINDLY_VERSION)

# Room first: at most "keep" backups, the newest stay.
if [ -d "$dir" ]; then
  find "$dir" -mindepth 1 -maxdepth 1 -type d -name '20*' | sort -r | tail -n "+$keep" | while read -r old; do rm -rf "$old"; done
fi

target="$dir/$(date -u +%Y-%m-%dT%H%M%SZ)"
note() { dc exec -T housekeeping python manage.py record_backup "$@" >/dev/null 2>&1 || true; }
finish() { if [ ! -f "$target/complete" ]; then rm -rf "$target"; note failed --release "$version"; fi; }
trap finish EXIT
umask 077
mkdir -p "$target"

encrypt() {
  gpg --batch --quiet --no-tty --symmetric --cipher-algo AES256 --pinentry-mode loopback \
    --passphrase-file "$secret" --output "$target/$1"
}
dc exec -T db pg_dump -U postgres -Fc kindly_accounts | encrypt accounts.dump.gpg
dc exec -T db pg_dump -U postgres -Fc kindly_data | encrypt data.dump.gpg
dc run --rm --no-deps -T --user 0 --entrypoint tar secrets-init --numeric-owner -C /run/kindly-secrets -cf - . \
  | encrypt secrets.tar.gpg
cp "$envfile" "$target/env"   # the settings; no secret is in there

echo "$version" > "$target/complete"
note ok --bytes "$(du -sb "$target" | cut -f1)" --release "$version"
say "Sicherung geschrieben: $target ($(du -sh "$target" | cut -f1))" "Backup written: $target ($(du -sh "$target" | cut -f1))"
