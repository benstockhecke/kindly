"""
DA-21 (data architecture review 2026-12-08, ADR-0115): indexes. A single
index on subject_id is dropped where a composite index starting with
subject_id covers the same lookups (and the cascade on deleting a person);
partial indexes hold only the rows the worker searches across persons.
Built and dropped CONCURRENTLY (no lock that stops writes), so not atomic.
"""

from django.contrib.postgres.operations import AddIndexConcurrently
from django.db import migrations, models


class Migration(migrations.Migration):
    atomic = False

    dependencies = [
        ("core", "0008_suggestion_orphaned"),
        ("meds", "0008_checks"),
    ]

    operations = [
        AddIndexConcurrently(
            model_name="medicationphoto",
            index=models.Index(
                condition=models.Q(("reading__status", "pending")), fields=["created_at"], name="meds_photo_pending"
            ),
        ),
    ]
