"""
Structure check against a real Garmin account; see sources/garmin/probe.py.

    docker --context kindly-dev compose exec worker python manage.py probe_garmin

The key is read hidden from the terminal (or, with --stdin, from standard
input) and only kept in memory. Delete it in Garmin Connect afterwards if it
was only meant for this test.
"""

import getpass
import sys

from django.core.management.base import BaseCommand, CommandError

from sources.garmin.probe import Probe


class Command(BaseCommand):
    help = "Check the structure of the Garmin Personal API with a real key, without storing or printing data."

    def add_arguments(self, parser):
        parser.add_argument("--stdin", action="store_true", help="Read the key from standard input.")

    def handle(self, *args, **options):
        if options["stdin"]:
            key = sys.stdin.readline().strip()
        elif sys.stdin.isatty():
            key = getpass.getpass("Garmin-API-Schlüssel (Eingabe wird nicht angezeigt): ").strip()
        else:
            raise CommandError("Needs an interactive terminal (docker compose exec without -T) or --stdin.")
        if not key:
            raise CommandError("No key entered.")
        try:
            Probe(key, self.stdout.write).run()
        finally:
            del key
