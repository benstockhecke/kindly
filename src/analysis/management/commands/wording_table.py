"""Every value of the analyses with the four parts of its sentences, for reading through (ADR-0168):
python manage.py wording_table > docs/zusammenhaenge-texte.md"""

from django.core.management.base import BaseCommand
from django.utils import translation


class Command(BaseCommand):
    help = "Print the sentence parts of every value as a Markdown table."

    def handle(self, *args, **options):
        from analysis import wording
        from analysis.data import feature_catalogue

        with translation.override("de"):
            self.stdout.write(wording.table(feature_catalogue()), ending="")
