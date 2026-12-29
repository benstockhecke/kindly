"""Using kindly without a network (ADR-0163): the person's devices and the entries taken once, own rows only."""

import django.db.models.deletion
from django.db import migrations, models

from core.isolation import backward, forward


class Migration(migrations.Migration):
    initial = True
    dependencies = [("core", "0003_pwned")]

    operations = [
        migrations.CreateModel(
            name="OfflineDevice",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("device", models.UUIDField()),
                ("label", models.CharField(blank=True, max_length=80)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("seen_at", models.DateTimeField(auto_now_add=True)),
                ("removed_at", models.DateTimeField(blank=True, null=True)),
                (
                    "subject",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={"db_table": "offline_device", "ordering": ["-seen_at"]},
        ),
        migrations.AddConstraint(
            model_name="offlinedevice",
            constraint=models.UniqueConstraint(fields=("subject", "device"), name="offline_device_once"),
        ),
        migrations.CreateModel(
            name="OnceKey",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("key", models.UUIDField()),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "subject",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={"db_table": "offline_once"},
        ),
        migrations.AddConstraint(
            model_name="oncekey",
            constraint=models.UniqueConstraint(fields=("subject", "key"), name="offline_once_key"),
        ),
        migrations.RunSQL(forward("offline_device"), backward("offline_device")),
        migrations.RunSQL(forward("offline_once"), backward("offline_once")),
    ]
