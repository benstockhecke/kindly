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
        ("reminders", "0004_same_subject"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddConstraint(
                    model_name="reminder",
                    constraint=models.CheckConstraint(
                        condition=models.Q(
                            ("start__isnull", True),
                            ("end__isnull", True),
                            ("start__lte", models.F("end")),
                            _connector="OR",
                        ),
                        name="reminder_order",
                    ),
                )
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        'ALTER TABLE reminder ADD CONSTRAINT reminder_order CHECK (start IS NULL OR "end" IS NULL OR start <= "end") NOT VALID',
                        "ALTER TABLE reminder VALIDATE CONSTRAINT reminder_order",
                    ],
                    "ALTER TABLE reminder DROP CONSTRAINT IF EXISTS reminder_order",
                )
            ],
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddConstraint(
                    model_name="remindermark",
                    constraint=models.CheckConstraint(
                        condition=models.Q(("state__in", ["done", "dismissed", "mailed"])), name="reminder_mark_state"
                    ),
                )
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        "ALTER TABLE reminder_mark ADD CONSTRAINT reminder_mark_state CHECK (state IN ('done', 'dismissed', 'mailed')) NOT VALID",
                        "ALTER TABLE reminder_mark VALIDATE CONSTRAINT reminder_mark_state",
                    ],
                    "ALTER TABLE reminder_mark DROP CONSTRAINT IF EXISTS reminder_mark_state",
                )
            ],
        ),
    ]
