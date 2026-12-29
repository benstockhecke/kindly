"""
Structure check against a real YAZIO account; see sources/yazio/probe.py.

    docker --context kindly-dev compose exec worker python manage.py probe_yazio

Everything is read hidden from the terminal and only kept in memory: the
YAZIO address and password, and the client id and secret of the YAZIO app
(from the community projects named in docs/quellen/yazio.md).
"""

import getpass
import sys

from django.core.management.base import BaseCommand, CommandError

from sources.yazio.probe import Probe


class Command(BaseCommand):
    help = "Check the structure of the YAZIO app interface with your own account, without storing or printing data."

    def handle(self, *args, **options):
        if not sys.stdin.isatty():
            raise CommandError("Needs an interactive terminal (docker compose exec without -T).")
        fields = [
            ("username", "YAZIO-E-Mail-Adresse"),
            ("password", "YAZIO-Passwort"),
            ("client_id", "client_id der YAZIO-App"),
            ("client_secret", "client_secret der YAZIO-App"),
        ]
        credentials = {}
        for key, label in fields:
            credentials[key] = getpass.getpass(f"{label} (Eingabe wird nicht angezeigt): ").strip()
            if not credentials[key]:
                raise CommandError(f"Nothing entered for {label}.")
        try:
            Probe(credentials, self.stdout.write).run()
        finally:
            credentials.clear()
        self.stdout.write("\nFertig. Es wurde nichts gespeichert. Gib die Ausgabe oben an Claude weiter.")
