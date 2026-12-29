"""
Structure check against a real Hevy account; see sources/hevy/probe.py.

    docker --context kindly-dev compose exec worker python manage.py probe_hevy

The key is read hidden from the terminal and only kept in memory. Revoke it at
developers.hevy.com afterwards.
"""

import getpass
import sys

from django.core.management.base import BaseCommand, CommandError

from sources.hevy.adapter import HevyAdapter
from sources.hevy.probe import Probe


class Command(BaseCommand):
    help = "Check the structure of the Hevy API with a real key, without storing or printing data."

    def handle(self, *args, **options):
        if not sys.stdin.isatty():
            raise CommandError("Needs an interactive terminal (docker compose exec without -T).")
        key = getpass.getpass("Hevy-API-Schlüssel (Eingabe wird nicht angezeigt): ").strip()
        if not key:
            raise CommandError("No key entered.")
        try:
            Probe(HevyAdapter(), {"api_key": key}, self.stdout.write).run()
        finally:
            del key
        self.stdout.write("\nFertig. Bitte den Schlüssel jetzt unter developers.hevy.com/api-key widerrufen.")
