from django.core.management.base import BaseCommand

from nutrition.loader import load
from nutrition.models import Food


class Command(BaseCommand):
    help = "Load the food tables (BLS 4.0, Ciqual 2025) into kindly's food database (ADR-0089)."

    def handle(self, *args, **options):
        self.stdout.write(f"{load(Food)} foods loaded")
