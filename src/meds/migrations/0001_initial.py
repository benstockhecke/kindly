"""Medication (ADR-0049): the person's own rows; readable for a share with the
area "medication" (accounts only, like documents)."""

import importlib
import uuid

import django.db.models.deletion
from django.db import migrations, models

from core.isolation import backward, forward

ACCOUNT = importlib.import_module("sharing.migrations.0007_only_values").ACCOUNT


def shared(table):
    return f"""CREATE POLICY shared_read ON {table} FOR SELECT TO kindly_web
        USING (subject_id = kindly_current_viewing_subject_id() AND EXISTS (
          SELECT 1 FROM share s WHERE {ACCOUNT.format(table=table)} AND s.kind = 'account'
            AND 'medication' = ANY(s.domains)))"""


class Migration(migrations.Migration):
    initial = True
    dependencies = [("core", "0003_pwned"), ("sharing", "0009_domains_choices")]

    operations = [
        migrations.CreateModel(
            name="Medication",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("uid", models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
                ("box", models.JSONField()),
                (
                    "form",
                    models.CharField(
                        default="tablet",
                        max_length=20,
                        choices=[
                            ("tablet", "Tablet or capsule"),
                            ("drops", "Drops or liquid"),
                            ("spray", "Spray or inhaler"),
                            ("injection", "Injection"),
                            ("patch", "Patch or ointment"),
                            ("other", "Other"),
                        ],
                    ),
                ),
                ("times", models.JSONField(default=list)),
                ("as_needed", models.BooleanField(default=False)),
                ("start", models.DateField(blank=True, null=True)),
                ("end", models.DateField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "subject",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={"db_table": "meds_medication"},
        ),
        migrations.CreateModel(
            name="MedicationEvent",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("kind", models.CharField(max_length=10)),
                ("day", models.DateField()),
                ("slot", models.CharField(blank=True, default="", max_length=5)),
                ("at", models.DateTimeField()),
                ("strength", models.PositiveSmallIntegerField(blank=True, null=True)),
                ("box", models.JSONField(blank=True, null=True)),
                (
                    "medication",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="events", to="meds.medication"
                    ),
                ),
                (
                    "subject",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={
                "db_table": "meds_event",
                "indexes": [models.Index(fields=["medication", "day"], name="meds_event_day")],
            },
        ),
        migrations.RunSQL(
            forward("meds_medication") + forward("meds_event") + [shared("meds_medication"), shared("meds_event")],
            ["DROP POLICY IF EXISTS shared_read ON meds_event", "DROP POLICY IF EXISTS shared_read ON meds_medication"]
            + backward("meds_event")
            + backward("meds_medication"),
        ),
    ]
