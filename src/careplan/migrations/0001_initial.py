"""The plan (ADR-0051): the person's own rows; the one who suggested a task
reads, adds and withdraws only their own suggestions, under the same rule as
calendar suggestions (planner 0002): an active account share with
"suggest_plan"."""

import importlib
import uuid

import django.db.models.deletion
from django.db import migrations, models

from core.isolation import backward, forward

_planner = importlib.import_module("planner.migrations.0002_suggestions")
SHARE = _planner.SHARE.replace("planner_entry", "careplan_task")
OWN = _planner.OWN

POLICIES = [
    f"CREATE POLICY suggest_read ON careplan_task FOR SELECT TO kindly_web USING ({OWN} AND {SHARE})",
    f"""CREATE POLICY suggest_add ON careplan_task FOR INSERT TO kindly_web
        WITH CHECK ({OWN} AND status = 'suggested' AND {SHARE})""",
    f"""CREATE POLICY suggest_withdraw ON careplan_task FOR DELETE TO kindly_web
        USING ({OWN} AND status = 'suggested' AND {SHARE})""",
]


class Migration(migrations.Migration):
    initial = True
    dependencies = [("core", "0003_pwned"), ("planner", "0002_suggestions")]

    operations = [
        migrations.CreateModel(
            name="Task",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("uid", models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
                (
                    "kind",
                    models.CharField(
                        choices=[("homework", "Task"), ("measure", "Measuring"), ("questionnaire", "Questionnaire")],
                        max_length=20,
                    ),
                ),
                ("box", models.JSONField()),
                ("spec", models.JSONField(default=dict)),
                ("times", models.JSONField(default=list)),
                ("weekdays", models.JSONField(default=list)),
                ("start", models.DateField()),
                ("end", models.DateField(blank=True, null=True)),
                (
                    "status",
                    models.CharField(
                        default="active",
                        max_length=20,
                        choices=[
                            ("suggested", "waiting"),
                            ("active", "accepted"),
                            ("declined", "declined"),
                            ("ended", "ended"),
                        ],
                    ),
                ),
                ("origin", models.CharField(default="self", max_length=20)),
                ("suggested_by", models.UUIDField(blank=True, null=True)),
                ("done_days", models.JSONField(default=list)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "subject",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={"db_table": "careplan_task"},
        ),
        migrations.RunSQL(
            forward("careplan_task") + POLICIES,
            [
                "DROP POLICY IF EXISTS suggest_withdraw ON careplan_task",
                "DROP POLICY IF EXISTS suggest_add ON careplan_task",
                "DROP POLICY IF EXISTS suggest_read ON careplan_task",
            ]
            + backward("careplan_task"),
        ),
    ]
