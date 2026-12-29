"""Medical parts and a person's groups under the pseudonym (ADR-0145)."""

import django.db.models.deletion
from django.db import migrations, models

from core.isolation import backward, forward


class Migration(migrations.Migration):
    dependencies = [("core", "0012_block_state")]

    operations = [
        migrations.CreateModel(
            name="MedicalPart",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("key", models.CharField(max_length=60, unique=True)),
                ("on", models.BooleanField(default=True)),
                ("everyone", models.BooleanField(default=True)),
                ("groups", models.JSONField(blank=True, default=list)),
                ("changed_at", models.DateTimeField(auto_now=True)),
            ],
            options={"db_table": "medical_part"},
        ),
        migrations.CreateModel(
            name="GroupMembership",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("group_id", models.PositiveIntegerField()),
                (
                    "subject",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={
                "db_table": "group_membership",
                "constraints": [models.UniqueConstraint(fields=("subject", "group_id"), name="group_membership_once")],
            },
        ),
        migrations.RunSQL(forward("group_membership"), backward("group_membership")),
    ]
