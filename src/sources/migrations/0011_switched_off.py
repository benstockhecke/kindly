"""Data types a person switched off (ADR-0030)."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("sources", "0010_sync_error_kind"),
    ]

    operations = [
        migrations.AddField(
            model_name="sourceconnection",
            name="switched_off",
            field=models.JSONField(blank=True, default=list),
        ),
    ]
