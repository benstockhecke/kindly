"""The operations log (ADR-0148)."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0014_block_audience")]

    operations = [
        migrations.CreateModel(
            name="OpsEvent",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("kind", models.CharField(max_length=12)),
                ("name", models.CharField(blank=True, default="", max_length=80)),
                ("status", models.CharField(max_length=12)),
                ("duration_ms", models.PositiveIntegerField(blank=True, null=True)),
                ("count", models.PositiveIntegerField(blank=True, null=True)),
                ("code", models.CharField(blank=True, default="", max_length=80)),
            ],
            options={"db_table": "ops_event", "indexes": [models.Index(fields=["kind", "-at"], name="ops_event_kind")]},
        ),
    ]
