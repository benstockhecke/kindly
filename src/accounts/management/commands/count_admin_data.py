"""
How much data lies under the pseudonyms of admin accounts (ADR-0141). Until 2026-12-09 admin accounts reached
parts of the user area and could store health data there. This command only counts, per table, and prints the
numbers, never content; nothing is changed. Whether anything is deleted, Ben decides.

    python manage.py count_admin_data
"""

from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import DatabaseError, models, transaction
from django.db.models import Q

from core.routers import DATABASE, database_for

# Not health data: the pseudonym itself, the profile (time zone, chosen modules) and the queue of jobs.
NOT_COUNTED = {"core.subject", "core.profilesettings", "core.job"}


def count_admin_data() -> dict[str, int]:
    from core.rls import subject_context

    admins = list(
        get_user_model().objects.filter(Q(is_staff=True) | Q(is_superuser=True)).values_list("subject_id", flat=True)
    )
    found: dict[str, int] = {}
    for model in apps.get_models():
        label = model._meta.label_lower
        if database_for(model._meta.app_label) != DATABASE or label in NOT_COUNTED or model._meta.proxy:
            continue
        if not any(isinstance(f, models.Field) and f.attname == "subject_id" for f in model._meta.concrete_fields):
            continue
        total = 0
        for subject_id in admins:
            try:
                with subject_context(subject_id), transaction.atomic(using=DATABASE):
                    total += model.objects.filter(subject_id=subject_id).count()
            except DatabaseError:  # a table this role may not read (credentials): not health data
                break
        if total:
            found[label] = total
    return found


class Command(BaseCommand):
    help = "Count (never show) the data stored under admin accounts' pseudonyms."

    def handle(self, *args, **options):
        found = count_admin_data()
        admins = get_user_model().objects.filter(Q(is_staff=True) | Q(is_superuser=True)).count()
        self.stdout.write(f"admin accounts: {admins}")
        for label, count in sorted(found.items()):
            self.stdout.write(f"{label}: {count}")
        self.stdout.write(f"total: {sum(found.values())}")
