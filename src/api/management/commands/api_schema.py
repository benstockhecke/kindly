"""Writes the API's contract (ADR-0162): ``manage.py api_schema > shared/openapi.json``."""

import json

from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Print the OpenAPI description of kindly's API."

    def handle(self, *args, **options):
        self.stdout.write(schema_text())


def schema_text() -> str:
    from api.root import api

    return json.dumps(api.get_openapi_schema(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"
