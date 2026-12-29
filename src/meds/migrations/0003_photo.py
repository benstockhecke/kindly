"""A photo of the package (ADR-0064): the person's own rows only, not shared."""

import uuid

import django.db.models.deletion
from django.db import migrations, models

from core.isolation import backward, forward


class Migration(migrations.Migration):
    dependencies = [("meds", "0002_supplements")]

    operations = [
        migrations.CreateModel(
            name="MedicationPhoto",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("uid", models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
                ("mime", models.CharField(max_length=20)),
                ("size", models.PositiveIntegerField()),
                ("key_box", models.JSONField()),
                ("nonce", models.BinaryField()),
                ("content", models.BinaryField()),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "medication",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="photo", to="meds.medication"
                    ),
                ),
                (
                    "subject",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={"db_table": "meds_photo"},
        ),
        migrations.RunSQL(forward("meds_photo"), backward("meds_photo")),
    ]
