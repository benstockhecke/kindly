#!/usr/bin/env bash
# The link for the very first administration account:   install/admin-link.sh you@example.org
# It works once and for one day. Opening it sets the password and the second factor. Later administration
# accounts are made in the administration itself; this command then refuses.
source "$(dirname "$0")/lib.sh"
need_docker
email=${1:?usage: install/admin-link.sh <email address>}
if dc exec -T web python manage.py invite_user "$email" --superuser --link 2>/dev/null; then exit 0; fi
# the account exists already and has no password yet: only a new link
if dc exec -T web python manage.py invite_user "$email" --superuser --resend --link 2>/dev/null; then exit 0; fi
fail "Es gibt schon ein Verwaltungskonto, das sich anmelden kann. Weitere legst du in der Verwaltung an; ein vergessenes Passwort setzt du auf der Anmeldeseite zurück." \
     "An administration account that can sign in exists already. Create further ones in the administration; reset a forgotten password on the sign-in page."
