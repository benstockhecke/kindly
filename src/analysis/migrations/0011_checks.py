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
        ("analysis", "0010_one_open_daily_run"),
        ("core", "0007_checks"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddConstraint(
                    model_name="analysisrun",
                    constraint=models.CheckConstraint(
                        condition=models.Q(
                            ("data_from__isnull", True),
                            ("data_to__isnull", True),
                            ("data_from__lte", models.F("data_to")),
                            _connector="OR",
                        ),
                        name="analysis_run_period",
                    ),
                )
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        "ALTER TABLE analysis_run ADD CONSTRAINT analysis_run_period CHECK (data_from IS NULL OR data_to IS NULL OR data_from <= data_to) NOT VALID",
                        "ALTER TABLE analysis_run VALIDATE CONSTRAINT analysis_run_period",
                    ],
                    "ALTER TABLE analysis_run DROP CONSTRAINT IF EXISTS analysis_run_period",
                )
            ],
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddConstraint(
                    model_name="analysisrun",
                    constraint=models.CheckConstraint(
                        condition=models.Q(("status__in", ["queued", "running", "done", "failed"])),
                        name="analysis_run_status",
                    ),
                )
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        "ALTER TABLE analysis_run ADD CONSTRAINT analysis_run_status CHECK (status IN ('queued', 'running', 'done', 'failed')) NOT VALID",
                        "ALTER TABLE analysis_run VALIDATE CONSTRAINT analysis_run_status",
                    ],
                    "ALTER TABLE analysis_run DROP CONSTRAINT IF EXISTS analysis_run_status",
                )
            ],
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddConstraint(
                    model_name="analysisrun",
                    constraint=models.CheckConstraint(
                        condition=models.Q(("requested_by__in", ["person", "service", "auto"])),
                        name="analysis_run_requester",
                    ),
                )
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        "ALTER TABLE analysis_run ADD CONSTRAINT analysis_run_requester CHECK (requested_by IN ('person', 'service', 'auto')) NOT VALID",
                        "ALTER TABLE analysis_run VALIDATE CONSTRAINT analysis_run_requester",
                    ],
                    "ALTER TABLE analysis_run DROP CONSTRAINT IF EXISTS analysis_run_requester",
                )
            ],
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddConstraint(
                    model_name="namedperiod",
                    constraint=models.CheckConstraint(
                        condition=models.Q(("start__lte", models.F("end"))), name="named_period_order"
                    ),
                )
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        'ALTER TABLE analysis_named_period ADD CONSTRAINT named_period_order CHECK (start <= "end") NOT VALID',
                        "ALTER TABLE analysis_named_period VALIDATE CONSTRAINT named_period_order",
                    ],
                    "ALTER TABLE analysis_named_period DROP CONSTRAINT IF EXISTS named_period_order",
                )
            ],
        ),
    ]
