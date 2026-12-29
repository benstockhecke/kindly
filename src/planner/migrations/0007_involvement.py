"""Whether an appointment of a shared calendar concerns the person (ADR-0191, 2026-12-18), with Row-Level
Security like the plan. The assistant process finds the people who described a shared calendar (sources 0026)."""

import django.db.models.deletion
from django.db import migrations, models

from core.isolation import backward, forward


class Migration(migrations.Migration):
    dependencies = [
        ("planner", "0006_worker_follows_trainings"),
        ("core", "0003_pwned"),
    ]

    operations = [
        migrations.CreateModel(
            name="Involvement",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("uid", models.CharField(max_length=300)),
                ("fingerprint", models.CharField(blank=True, default="", max_length=64)),
                ("involves", models.BooleanField()),
                ("by", models.CharField(max_length=10)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "subject",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={
                "db_table": "planner_involvement",
                "constraints": [
                    models.UniqueConstraint(fields=("subject", "uid"), name="planner_involvement_once"),
                    models.CheckConstraint(
                        condition=models.Q(by__in=["model", "person"]), name="planner_involvement_by"
                    ),
                ],
            },
        ),
        migrations.RunSQL(forward("planner_involvement"), backward("planner_involvement")),
    ]
