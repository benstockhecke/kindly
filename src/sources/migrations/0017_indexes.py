"""
DA-21 (data architecture review 2026-12-08, ADR-0115): indexes. A single
index on subject_id is dropped where a composite index starting with
subject_id covers the same lookups (and the cascade on deleting a person);
partial indexes hold only the rows the worker searches across persons.
Built and dropped CONCURRENTLY (no lock that stops writes), so not atomic.
"""

import django.db.models.deletion
from django.contrib.postgres.operations import AddIndexConcurrently
from django.db import migrations, models


class Migration(migrations.Migration):
    atomic = False

    dependencies = [
        ("core", "0008_suggestion_orphaned"),
        ("sources", "0016_checks"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AlterField(
                    model_name="rawrecord",
                    name="subject",
                    field=models.ForeignKey(
                        db_index=False,
                        on_delete=django.db.models.deletion.DB_CASCADE,
                        related_name="+",
                        to="core.subject",
                    ),
                ),
            ],
            database_operations=[
                migrations.RunSQL(
                    "DROP INDEX CONCURRENTLY IF EXISTS raw_record_subject_id_16a2bb61",
                    "CREATE INDEX CONCURRENTLY IF NOT EXISTS raw_record_subject_id_16a2bb61 ON raw_record (subject_id)",
                )
            ],
        ),
        AddIndexConcurrently(
            model_name="sourceaction",
            index=models.Index(
                condition=models.Q(("status", "pending")), fields=["created_at"], name="source_action_pending"
            ),
        ),
    ]
