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
        ("planner", "0002_suggestions"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddConstraint(
                    model_name="planentry",
                    constraint=models.CheckConstraint(
                        condition=models.Q(("status__in", ["planned", "suggested", "declined", "done", "skipped"])),
                        name="planner_entry_status",
                    ),
                )
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        "ALTER TABLE planner_entry ADD CONSTRAINT planner_entry_status CHECK (status IN ('planned', 'suggested', 'declined', 'done', 'skipped')) NOT VALID",
                        "ALTER TABLE planner_entry VALIDATE CONSTRAINT planner_entry_status",
                    ],
                    "ALTER TABLE planner_entry DROP CONSTRAINT IF EXISTS planner_entry_status",
                )
            ],
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddConstraint(
                    model_name="planentry",
                    constraint=models.CheckConstraint(
                        condition=models.Q(("origin__in", ["self", "professional", "assistant"])),
                        name="planner_entry_origin",
                    ),
                )
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        "ALTER TABLE planner_entry ADD CONSTRAINT planner_entry_origin CHECK (origin IN ('self', 'professional', 'assistant')) NOT VALID",
                        "ALTER TABLE planner_entry VALIDATE CONSTRAINT planner_entry_origin",
                    ],
                    "ALTER TABLE planner_entry DROP CONSTRAINT IF EXISTS planner_entry_origin",
                )
            ],
        ),
    ]
