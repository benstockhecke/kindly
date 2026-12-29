#!/usr/bin/env bash
# Updates kindly to the newest version:   install/update.sh            (or: install/update.sh v1.2.3)
# Order: backup first, then the new version, then a check that kindly answers. If the check fails, the
# script says how to go back to the backup it has just made. It never deletes data by itself.
source "$(dirname "$0")/lib.sh"

main() {  # read whole before it runs: fetching the new version replaces this very file
need_docker
need curl "Installiere das Paket curl." "Install the package curl."

current=$(setting KINDLY_VERSION)
[ "$(setting KINDLY_REGISTRY)" = kindly-local ] && fail \
  "Diese Installation wurde aus dem Quelltext gebaut. Hole den neuen Quelltext und rufe install.sh --build auf." \
  "This installation was built from the source. Fetch the new source and call install.sh --build."
target=${1:-$(latest_version)}
[ -n "$target" ] || fail "Ich finde keine veröffentlichte Version." "I find no released version."
if [ "$target" = "$current" ]; then
  wait_once || fail \
    "$current ist die neueste Version, aber kindly antwortet nicht. Sieh nach mit: install/check.sh" \
    "$current is the newest version, but kindly does not answer. Look with: install/check.sh"
  say "kindly ist aktuell ($current)." "kindly is up to date ($current)."
  exit 0
fi

step "Sicherung vor der Aktualisierung" "Backup before the update"
"$KINDLY_HOME/install/backup.sh"
backup=$(find "$KINDLY_HOME/backups" -mindepth 1 -maxdepth 1 -type d -name '20*' | sort | tail -1)

step "Version $target laden" "Fetching version $target"
cp "$KINDLY_HOME/compose.yaml" "$KINDLY_HOME/compose.yaml.before"
cp "$KINDLY_HOME/compose.release.yaml" "$KINDLY_HOME/compose.release.yaml.before"
fetch_files "$target"
put KINDLY_VERSION "$target"
retry dc pull -q

step "kindly neu starten" "Restarting kindly"
if start_stack; then
  say "kindly läuft jetzt mit $target (vorher $current)." "kindly now runs $target (before: $current)."
  docker image prune -f >/dev/null 2>&1 || true
  exit 0
fi

say "kindly antwortet mit $target nicht. Deine Daten sind in der Sicherung $backup." \
    "kindly does not answer with $target. Your data are in the backup $backup." >&2
say "So gehst du zurück auf $current:" "This is how you go back to $current:" >&2
cat >&2 <<BACK
    cd $KINDLY_HOME
    docker compose down -v
    mv compose.yaml.before compose.yaml && mv compose.release.yaml.before compose.release.yaml
    install/restore.sh $backup
BACK
exit 1
}
main "$@"; exit
