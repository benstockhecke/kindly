#!/usr/bin/env bash
# The password of the mailbox kindly sends with:   install/mail.sh [--test you@example.org]
#
# Asks for the password without showing it and stores it where only kindly reads it (never in .env, never in
# a log). Run it yourself, in your own terminal: a password typed here is seen by nobody else, not even by an
# AI assistant that helps you. From a file instead:  install/mail.sh < file
# --test sends a mail to that address afterwards, to see that sending works.
source "$(dirname "$0")/lib.sh"
need_docker
test_to=""
only_test=false
while [ $# -gt 0 ]; do
  case "$1" in
    --test) test_to=${2:?--test needs an address}; shift 2 ;;
    --test-only) only_test=true; test_to=${2:?--test-only needs an address}; shift 2 ;;
    *) fail "Unbekannte Option $1" "Unknown option $1" ;;
  esac
done
[ "$(setting KINDLY_MAIL)" = smtp ] || fail \
  "Diese Installation verschickt Mails nicht über ein Postfach (KINDLY_MAIL in .env)." \
  "This installation does not send mail through a mailbox (KINDLY_MAIL in .env)."

if ! $only_test; then
  if [ -t 0 ]; then
    say "Passwort des Postfachs $(setting KINDLY_EMAIL_USER) (wird nicht angezeigt), dann Enter:" \
        "Password of the mailbox $(setting KINDLY_EMAIL_USER) (not shown), then Enter:"
    read -rs password
    printf '\n'
  else
    IFS= read -r password || true
  fi
  [ -n "${password:-}" ] || fail "Kein Passwort eingegeben." "No password entered."
  printf '%s' "$password" | store_mail_password
  unset password
  say "Gespeichert." "Stored."
fi

if [ -n "$test_to" ]; then
  if dc exec -T web python manage.py sendtestemail "$test_to" >/dev/null 2>&1; then
    say "Eine Testmail ist an $test_to unterwegs. Sieh in dein Postfach (auch in den Spam-Ordner)." \
        "A test mail is on its way to $test_to. Look into your mailbox (the spam folder too)."
  else
    fail "Der Mailserver hat die Testmail abgelehnt. Prüfe Server, Port, Benutzername (Zeilen KINDLY_EMAIL_ in .env) und das Passwort." \
         "The mail server refused the test mail. Check server, port, user name (lines KINDLY_EMAIL_ in .env) and the password."
  fi
fi
