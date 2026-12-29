"""
Translate raw data into the common model again (ADR-0015, ADR-0113), as the owner role:

    python manage.py remap          # a job per pseudonym for the worker (on every deploy, daily)
    python manage.py remap --all    # everything again, by the worker
    python manage.py remap --now    # here and now, waiting for it (by hand)

The deploy no longer waits for a recomputation (DA-04): it only queues it.
"""

from django.core.management.base import BaseCommand

from health.service import queue_remap, remap_subjects


class Command(BaseCommand):
    help = "Queue the translation of pending raw records into the common model."

    def add_arguments(self, parser):
        parser.add_argument("--all", action="store_true", help="translate every record again")
        parser.add_argument("--now", action="store_true", help="translate here and wait, instead of the worker")

    def handle(self, *args, all=False, now=False, **options):
        if now:
            totals = remap_subjects(everything=all)
            self.stdout.write(" ".join(f"{k}={v}" for k, v in totals.items()))
        else:
            self.stdout.write(f"queued={queue_remap(everything=all)}")
