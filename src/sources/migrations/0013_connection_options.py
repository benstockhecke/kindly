"""Settings of the person per source, e.g. where kindly's tasks go (ADR-0091)."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("sources", "0012_source_action"),
    ]

    operations = [
        migrations.AddField(
            model_name="sourceconnection",
            name="options",
            field=models.JSONField(blank=True, default=dict),
        ),
    ]
