"""Beginnings of titles that never count as load (request, 2026-12-20, one encrypted row per person, with Row-Level
Security like the plan."""

import django.db.models.deletion
from django.db import migrations, models

from core.isolation import backward, forward


class Migration(migrations.Migration):
    dependencies = [
        ("planner", "0007_involvement"),
        ("core", "0003_pwned"),
    ]

    operations = [
        migrations.CreateModel(
            name="LoadRules",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("box", models.JSONField()),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "subject",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={"db_table": "planner_load_rules"},
        ),
        migrations.RunSQL(forward("planner_load_rules"), backward("planner_load_rules")),
    ]
