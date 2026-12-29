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
        ("sources", "0015_same_subject"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddConstraint(
                    model_name="schedule",
                    constraint=models.CheckConstraint(
                        condition=models.Q(
                            ("analysis_hour__gte", 0),
                            ("analysis_hour__lte", 23),
                            ("sync_minutes__gte", 15),
                            ("sync_minutes__lte", 1440),
                        ),
                        name="schedule_setting_ranges",
                    ),
                )
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        "ALTER TABLE schedule_setting ADD CONSTRAINT schedule_setting_ranges CHECK (sync_minutes >= 15 AND sync_minutes <= 1440 AND analysis_hour >= 0 AND analysis_hour <= 23) NOT VALID",
                        "ALTER TABLE schedule_setting VALIDATE CONSTRAINT schedule_setting_ranges",
                    ],
                    "ALTER TABLE schedule_setting DROP CONSTRAINT IF EXISTS schedule_setting_ranges",
                )
            ],
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddConstraint(
                    model_name="sourceaction",
                    constraint=models.CheckConstraint(
                        condition=models.Q(("status__in", ["pending", "done", "failed"])), name="source_action_status"
                    ),
                )
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        "ALTER TABLE source_action ADD CONSTRAINT source_action_status CHECK (status IN ('pending', 'done', 'failed')) NOT VALID",
                        "ALTER TABLE source_action VALIDATE CONSTRAINT source_action_status",
                    ],
                    "ALTER TABLE source_action DROP CONSTRAINT IF EXISTS source_action_status",
                )
            ],
        ),
    ]
