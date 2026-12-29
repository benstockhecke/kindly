"""Sums of use per week, without any person (Zielgruppen Z0.2, ADR-0122). No Row-Level Security: there is
no pseudonym in it; the grants are in core/grants_data.sql."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0010_profile_fields")]

    operations = [
        migrations.CreateModel(
            name="UsageCount",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("week", models.DateField()),
                ("metric", models.CharField(max_length=20)),
                ("key", models.CharField(blank=True, default="", max_length=60)),
                ("count", models.PositiveIntegerField(default=0)),
            ],
            options={
                "db_table": "usage_count",
                "constraints": [models.UniqueConstraint(fields=("week", "metric", "key"), name="usage_count_once")],
            },
        ),
    ]
