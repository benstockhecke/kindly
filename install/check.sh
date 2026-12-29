#!/usr/bin/env bash
# Looks whether this installation is healthy:   install/check.sh
# One line per check: OK, NOTE (works, but look at it) or FAIL. Ends with 1 if something failed. It shows no
# secrets and changes nothing.
source "$(dirname "$0")/lib.sh"
failed=0
ok() { printf 'OK    %s\n' "$(say "$1" "$2")"; }
note() { printf 'NOTE  %s\n' "$(say "$1" "$2")"; }
bad() { printf 'FAIL  %s\n' "$(say "$1" "$2")"; failed=1; }

if ! docker info >/dev/null 2>&1; then
  bad "Docker läuft nicht, oder dieser Benutzer darf es nicht benutzen." "Docker is not running, or this user may not use it."
  exit 1
fi
[ -f "$envfile" ] || { bad "kindly ist hier nicht installiert (keine .env)." "kindly is not installed here (no .env)."; exit 1; }
host=$(setting KINDLY_HOSTS | cut -d, -f1 | tr -d ' ')
ok "Version $(setting KINDLY_VERSION), Adresse https://$host" "version $(setting KINDLY_VERSION), address https://$host"

# every service that should run, runs
down=$(dc ps --all --format '{{.Service}} {{.State}} {{.Health}}' 2>/dev/null | awk '$1 !~ /^(secrets-init|migrate)$/ && ($2 != "running" || $3 == "unhealthy") {print $1}' | tr '\n' ' ')
if [ -n "$down" ]; then
  bad "Diese Dienste laufen nicht: $down" "These services are not running: $down"
elif [ -z "$(dc ps -q 2>/dev/null)" ]; then
  bad "kindly ist angehalten. Starten: cd $KINDLY_HOME && docker compose up -d" "kindly is stopped. Start: cd $KINDLY_HOME && docker compose up -d"
else
  ok "alle Dienste laufen" "all services are running"
fi

if wait_once; then ok "kindly antwortet" "kindly answers"; else bad "kindly antwortet nicht (docker compose logs web)" "kindly does not answer (docker compose logs web)"; fi

if [ "$(setting KINDLY_TLS)" = acme ]; then
  address=$(getent ahostsv4 "$host" 2>/dev/null | awk '{print $1; exit}')
  if [ -z "$address" ]; then
    bad "Die Domain $host zeigt nirgendwohin (kein DNS-Eintrag)." "The domain $host points nowhere (no DNS record)."
  elif grep -qw "$address" <<< "$(ip -o -4 addr show 2>/dev/null)"; then
    ok "die Domain $host zeigt auf diesen Server ($address)" "the domain $host points to this server ($address)"
  else
    note "Die Domain $host zeigt auf $address; dieser Server hat diese Adresse nicht selbst." "The domain $host points to $address; this server does not hold that address itself."
  fi
  if curl -fsS -o /dev/null --max-time 20 "https://$host/accounts/login/" 2>/dev/null; then
    ok "https://$host ist erreichbar, das Zertifikat ist gültig" "https://$host is reachable, the certificate is valid"
  else
    bad "https://$host ist nicht erreichbar oder hat kein gültiges Zertifikat (docker compose logs caddy)." \
        "https://$host is not reachable or has no valid certificate (docker compose logs caddy)."
  fi
else
  if curl -kfsS -o /dev/null --max-time 20 "https://$host/accounts/login/" 2>/dev/null; then
    ok "https://$host ist erreichbar (eigenes Zertifikat, der Browser warnt einmal)" "https://$host is reachable (own certificate, the browser warns once)"
  else
    bad "https://$host ist nicht erreichbar." "https://$host is not reachable."
  fi
fi

if [ "$(setting KINDLY_MAIL)" = smtp ]; then
  if dc exec -T web test -s /run/secrets/kindly/email_password 2>/dev/null; then
    ok "Mailversand über $(setting KINDLY_EMAIL_HOST); testen: install/mail.sh --test-only <Adresse>" "mail goes through $(setting KINDLY_EMAIL_HOST); test: install/mail.sh --test-only <address>"
  else
    bad "Das Passwort des Postfachs fehlt: install/mail.sh" "The password of the mailbox is missing: install/mail.sh"
  fi
else
  note "Mails gehen nicht nach außen; sie liegen unter https://$host/mailpit/" "Mail does not leave; it lies at https://$host/mailpit/"
fi

[ -s "$KINDLY_HOME/backup-password" ] && ok "Sicherungspasswort vorhanden" "backup password present" \
  || bad "Die Datei backup-password fehlt." "The file backup-password is missing."
newest=$(find "$KINDLY_HOME/backups" -mindepth 2 -maxdepth 2 -name complete -mmin -1560 2>/dev/null | head -1)
if [ -n "$newest" ]; then
  ok "letzte Sicherung jünger als 26 Stunden" "newest backup younger than 26 hours"
else
  bad "Keine Sicherung aus den letzten 26 Stunden: install/backup.sh" "No backup from the last 26 hours: install/backup.sh"
fi
if grep -q "$KINDLY_HOME/install/backup.sh" <<< "$(crontab -l 2>/dev/null)"; then
  ok "nächtliche Sicherung eingerichtet" "nightly backup set up"
else
  note "Keine nächtliche Sicherung eingerichtet (crontab)." "No nightly backup set up (crontab)."
fi
free=$(df -Pm "$KINDLY_HOME" | awk 'NR==2 {print $4}')
if [ "$free" -lt 2000 ]; then bad "Nur noch $free MB frei." "Only $free MB free."; else ok "$free MB frei" "$free MB free"; fi
exit "$failed"
