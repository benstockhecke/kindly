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
        ("core", "0006_profile_settings"),
    ]

    operations = [
        migrations.AlterField(
            model_name="job",
            name="status",
            field=models.CharField(
                choices=[("queued", "queued"), ("running", "running"), ("failed", "failed")],
                default="queued",
                max_length=10,
            ),
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddConstraint(
                    model_name="exportfile",
                    constraint=models.CheckConstraint(
                        condition=models.Q(("status__in", ["pending", "running", "done", "failed"])),
                        name="export_file_status",
                    ),
                )
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        "ALTER TABLE export_file ADD CONSTRAINT export_file_status CHECK (status IN ('pending', 'running', 'done', 'failed')) NOT VALID",
                        "ALTER TABLE export_file VALIDATE CONSTRAINT export_file_status",
                    ],
                    "ALTER TABLE export_file DROP CONSTRAINT IF EXISTS export_file_status",
                )
            ],
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddConstraint(
                    model_name="job",
                    constraint=models.CheckConstraint(
                        condition=models.Q(("status__in", ["queued", "running", "failed"])), name="worker_job_status"
                    ),
                )
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        "ALTER TABLE worker_job ADD CONSTRAINT worker_job_status CHECK (status IN ('queued', 'running', 'failed')) NOT VALID",
                        "ALTER TABLE worker_job VALIDATE CONSTRAINT worker_job_status",
                    ],
                    "ALTER TABLE worker_job DROP CONSTRAINT IF EXISTS worker_job_status",
                )
            ],
        ),
    ]
