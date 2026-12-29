"""Women's health (ADR-0053): settings, own rows only."""

import django.db.models.deletion
from django.db import migrations, models

from core.isolation import backward, forward


class Migration(migrations.Migration):
    initial = True
    dependencies = [("core", "0003_pwned")]

    operations = [
        migrations.CreateModel(
            name="WomenSettings",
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
            options={"db_table": "women_settings"},
        ),
        migrations.RunSQL(forward("women_settings"), backward("women_settings")),
    ]
