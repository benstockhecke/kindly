"""When the worker fetches data and does the daily analyses (ADR-0027): one
row, set in the administration. No personal data, so no Row-Level
Security (like the catalogue)."""

import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("sources", "0008_mapping"),
    ]

    operations = [
        migrations.CreateModel(
            name="Schedule",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                (
                    "sync_minutes",
                    models.PositiveIntegerField(
                        default=60,
                        verbose_name="Fetch every (minutes)",
                        validators=[
                            django.core.validators.MinValueValidator(15),
                            django.core.validators.MaxValueValidator(1440),
                        ],
                    ),
                ),
                ("source_minutes", models.JSONField(blank=True, default=dict)),
                (
                    "analysis_hour",
                    models.PositiveSmallIntegerField(
                        default=5,
                        verbose_name="Daily analyses at (hour)",
                        validators=[
                            django.core.validators.MinValueValidator(0),
                            django.core.validators.MaxValueValidator(23),
                        ],
                    ),
                ),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"db_table": "schedule_setting", "verbose_name": "schedule"},
        ),
    ]
