"""
DA-06 (data architecture review 2026-12-08, ADR-0114): business rules in the
database, not only in Python: orders (start before end), ranges and the
status values Row-Level Security policies rely on.

Each CHECK is added NOT VALID (no scan under an exclusive lock) and then
validated (a scan that lets reads and writes go on). Not atomic for that
reason: each statement commits on its own. The checks of schema.md C1 found
no violating row on kindly-dev.
"""

from django.db import migrations, models


class Migration(migrations.Migration):
    atomic = False

    dependencies = [
        ("core", "0007_checks"),
        ("goals", "0001_initial"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddConstraint(
                    model_name="experiment",
                    constraint=models.CheckConstraint(condition=models.Q(("days__gt", 0)), name="experiment_days"),
                )
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        "ALTER TABLE experiment ADD CONSTRAINT experiment_days CHECK (days > 0) NOT VALID",
                        "ALTER TABLE experiment VALIDATE CONSTRAINT experiment_days",
                    ],
                    "ALTER TABLE experiment DROP CONSTRAINT IF EXISTS experiment_days",
                )
            ],
        ),
    ]
