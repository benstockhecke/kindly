"""Reading the package and looking up the active ingredient (ADR-0065).
The worker finds photos and lookups waiting; reading and writing happens in
the person's context like every other job."""

import uuid

import django.db.models.deletion
from django.db import migrations, models

from core.isolation import backward, forward

PENDING = [
    """CREATE POLICY worker_pending ON meds_photo FOR SELECT TO kindly_worker
       USING (reading->>'status' = 'pending')""",
    """CREATE POLICY worker_pending ON meds_lookup FOR SELECT TO kindly_worker
       USING (status = 'pending')""",
]


class Migration(migrations.Migration):
    dependencies = [("meds", "0003_photo")]

    operations = [
        migrations.AddField(model_name="medicationphoto", name="reading", field=models.JSONField(default=dict)),
        migrations.CreateModel(
            name="MedicationLookup",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("uid", models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
                ("status", models.CharField(default="pending", max_length=12)),
                ("box", models.JSONField()),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "medication",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="lookup", to="meds.medication"
                    ),
                ),
                (
                    "subject",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={"db_table": "meds_lookup"},
        ),
        migrations.RunSQL(
            forward("meds_lookup") + PENDING,
            [
                "DROP POLICY IF EXISTS worker_pending ON meds_lookup",
                "DROP POLICY IF EXISTS worker_pending ON meds_photo",
            ]
            + backward("meds_lookup"),
        ),
    ]
