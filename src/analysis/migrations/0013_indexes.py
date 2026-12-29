"""
DA-21 (data architecture review 2026-12-08, ADR-0115): indexes. A single
index on subject_id is dropped where a composite index starting with
subject_id covers the same lookups (and the cascade on deleting a person);
partial indexes hold only the rows the worker searches across persons.
Built and dropped CONCURRENTLY (no lock that stops writes), so not atomic.
"""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    atomic = False

    dependencies = [
        ("analysis", "0012_features_mark"),
        ("core", "0008_suggestion_orphaned"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AlterField(
                    model_name="featurevalue",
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
                    "DROP INDEX CONCURRENTLY IF EXISTS feature_value_subject_id_fef4f02b",
                    "CREATE INDEX CONCURRENTLY IF NOT EXISTS feature_value_subject_id_fef4f02b ON feature_value (subject_id)",
                )
            ],
        ),
    ]
