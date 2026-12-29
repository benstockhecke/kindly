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
        ("assistant", "0006_database_defaults"),
        ("core", "0007_checks"),
    ]

    operations = [
        migrations.AlterField(
            model_name="message",
            name="role",
            field=models.CharField(
                choices=[("user", "user"), ("assistant", "assistant"), ("notice", "notice")], max_length=12
            ),
        ),
        migrations.AlterField(
            model_name="message",
            name="status",
            field=models.CharField(
                choices=[("pending", "pending"), ("running", "running"), ("done", "done"), ("error", "error")],
                default="done",
                max_length=12,
            ),
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddConstraint(
                    model_name="message",
                    constraint=models.CheckConstraint(
                        condition=models.Q(("role__in", ["user", "assistant", "notice"])), name="assistant_message_role"
                    ),
                )
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        "ALTER TABLE assistant_message ADD CONSTRAINT assistant_message_role CHECK (role IN ('user', 'assistant', 'notice')) NOT VALID",
                        "ALTER TABLE assistant_message VALIDATE CONSTRAINT assistant_message_role",
                    ],
                    "ALTER TABLE assistant_message DROP CONSTRAINT IF EXISTS assistant_message_role",
                )
            ],
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddConstraint(
                    model_name="message",
                    constraint=models.CheckConstraint(
                        condition=models.Q(("status__in", ["pending", "running", "done", "error"])),
                        name="assistant_message_status",
                    ),
                )
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        "ALTER TABLE assistant_message ADD CONSTRAINT assistant_message_status CHECK (status IN ('pending', 'running', 'done', 'error')) NOT VALID",
                        "ALTER TABLE assistant_message VALIDATE CONSTRAINT assistant_message_status",
                    ],
                    "ALTER TABLE assistant_message DROP CONSTRAINT IF EXISTS assistant_message_status",
                )
            ],
        ),
    ]
