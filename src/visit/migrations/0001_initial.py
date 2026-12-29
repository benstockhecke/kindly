"""Report for an appointment and emergency card (ADR-0052): own rows only."""

import django.db.models.deletion
from django.db import migrations, models

from core.isolation import backward, forward


class Migration(migrations.Migration):
    initial = True
    dependencies = [("core", "0003_pwned")]

    operations = [
        migrations.CreateModel(
            name="VisitNote",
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
            options={"db_table": "visit_note"},
        ),
        migrations.CreateModel(
            name="EmergencyCard",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("box", models.JSONField()),
                ("contacts", models.JSONField(default=list)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "subject",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={"db_table": "visit_emergency_card"},
        ),
        migrations.RunSQL(
            forward("visit_note") + forward("visit_emergency_card"),
            backward("visit_emergency_card") + backward("visit_note"),
        ),
    ]
