"""Writes the addresses the app answers (ADR-0162): ``manage.py app_routes > shared/routes.json``."""

import json

from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Print the addresses that Django hands to the app's shell."

    def handle(self, *args, **options):
        self.stdout.write(routes_text())


def routes_text() -> str:
    from core import spa

    return json.dumps(spa.routes(), indent=2, ensure_ascii=False) + "\n"
