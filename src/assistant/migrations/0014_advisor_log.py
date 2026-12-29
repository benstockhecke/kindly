"""What an outside advisor asked kindly and what came of it (ADR-0191), with Row-Level Security like the chat."""

import uuid

import django.db.models.deletion
from django.db import migrations, models

from core.isolation import backward, forward


class Migration(migrations.Migration):
    dependencies = [
        ("assistant", "0013_calendars"),
        ("core", "0003_pwned"),
    ]

    operations = [
        migrations.CreateModel(
            name="AdvisorLog",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("uid", models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
                ("tool", models.CharField(max_length=12)),
                ("verdict", models.CharField(blank=True, default="", max_length=10)),
                ("decision", models.CharField(blank=True, default="", max_length=12)),
                ("box", models.JSONField(default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "subject",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={
                "db_table": "assistant_advisor_log",
                "indexes": [models.Index(fields=["subject", "created_at"], name="assistant_a_subject_ce7589_idx")],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(tool__in=["guidance", "check", "ask", "decision"]), name="advisor_log_tool"
                    ),
                    models.CheckConstraint(
                        condition=models.Q(verdict__in=["", "ok", "concerns", "veto"]), name="advisor_log_verdict"
                    ),
                    models.CheckConstraint(
                        condition=models.Q(decision__in=["", "followed", "overruled", "changed"]),
                        name="advisor_log_decision",
                    ),
                ],
            },
        ),
        migrations.RunSQL(forward("assistant_advisor_log"), backward("assistant_advisor_log")),
    ]
