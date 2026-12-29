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
        ("careplan", "0004_support_package"),
        ("core", "0007_checks"),
    ]

    operations = [
        migrations.AlterField(
            model_name="task",
            name="origin",
            field=models.CharField(
                choices=[("self", "self"), ("professional", "professional"), ("assistant", "assistant")],
                default="self",
                max_length=20,
            ),
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddConstraint(
                    model_name="task",
                    constraint=models.CheckConstraint(
                        condition=models.Q(("end__isnull", True), ("start__lte", models.F("end")), _connector="OR"),
                        name="careplan_task_order",
                    ),
                )
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        'ALTER TABLE careplan_task ADD CONSTRAINT careplan_task_order CHECK ("end" IS NULL OR start <= "end") NOT VALID',
                        "ALTER TABLE careplan_task VALIDATE CONSTRAINT careplan_task_order",
                    ],
                    "ALTER TABLE careplan_task DROP CONSTRAINT IF EXISTS careplan_task_order",
                )
            ],
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddConstraint(
                    model_name="task",
                    constraint=models.CheckConstraint(
                        condition=models.Q(("status__in", ["suggested", "active", "declined", "ended"])),
                        name="careplan_task_status",
                    ),
                )
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        "ALTER TABLE careplan_task ADD CONSTRAINT careplan_task_status CHECK (status IN ('suggested', 'active', 'declined', 'ended')) NOT VALID",
                        "ALTER TABLE careplan_task VALIDATE CONSTRAINT careplan_task_status",
                    ],
                    "ALTER TABLE careplan_task DROP CONSTRAINT IF EXISTS careplan_task_status",
                )
            ],
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddConstraint(
                    model_name="task",
                    constraint=models.CheckConstraint(
                        condition=models.Q(("origin__in", ["self", "professional", "assistant"])),
                        name="careplan_task_origin",
                    ),
                )
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        "ALTER TABLE careplan_task ADD CONSTRAINT careplan_task_origin CHECK (origin IN ('self', 'professional', 'assistant')) NOT VALID",
                        "ALTER TABLE careplan_task VALIDATE CONSTRAINT careplan_task_origin",
                    ],
                    "ALTER TABLE careplan_task DROP CONSTRAINT IF EXISTS careplan_task_origin",
                )
            ],
        ),
    ]
