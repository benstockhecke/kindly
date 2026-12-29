"""
Finish account deletions that were requested but interrupted (ADR-0008).

Runs on every start of the "migrate" service; can also be run by hand:
    python manage.py complete_account_deletions
"""

from django.core.management.base import BaseCommand

from accounts.data import complete_account_deletions


class Command(BaseCommand):
    help = "Finish interrupted account deletions."

    def handle(self, *args, **options):
        count = complete_account_deletions()
        if count:
            self.stdout.write(f"Completed {count} account deletion(s).")
