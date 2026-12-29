"""Supplements as a kind of medication and intake without reminder (ADR-0063)."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("meds", "0001_initial")]

    operations = [
        migrations.AddField(
            model_name="medication",
            name="kind",
            field=models.CharField(
                choices=[("medication", "Medication"), ("supplement", "Supplement")],
                default="medication",
                max_length=12,
            ),
        ),
        migrations.AddField(model_name="medication", name="remind", field=models.BooleanField(default=True)),
        migrations.AlterField(
            model_name="medication",
            name="form",
            field=models.CharField(
                choices=[
                    ("tablet", "Tablet or capsule"),
                    ("drops", "Drops or liquid"),
                    ("powder", "Powder"),
                    ("spray", "Spray or inhaler"),
                    ("injection", "Injection"),
                    ("patch", "Patch or ointment"),
                    ("other", "Other"),
                ],
                default="tablet",
                max_length=20,
            ),
        ),
    ]
