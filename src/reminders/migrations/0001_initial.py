"""Reminders (ADR-0048): only the person's own rows."""

import uuid

import django.db.models.deletion
from django.db import migrations, models

from core.isolation import backward, forward


class Migration(migrations.Migration):
    initial = True
    dependencies = [("core", "0003_pwned")]

    operations = [
        migrations.CreateModel(
            name="Reminder",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("uid", models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
                ("kind", models.CharField(max_length=20)),
                ("ref", models.CharField(blank=True, default="", max_length=64)),
                ("box", models.JSONField(blank=True, null=True)),
                ("times", models.JSONField(default=list)),
                ("weekdays", models.JSONField(default=list)),
                ("start", models.DateField(blank=True, null=True)),
                ("end", models.DateField(blank=True, null=True)),
                ("by_email", models.BooleanField(default=False)),
                ("active", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "subject",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={"db_table": "reminder"},
        ),
        migrations.CreateModel(
            name="ReminderMark",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("day", models.DateField()),
                ("time", models.CharField(max_length=5)),
                ("state", models.CharField(max_length=10)),
                ("at", models.DateTimeField(auto_now_add=True)),
                (
                    "reminder",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="marks", to="reminders.reminder"
                    ),
                ),
                (
                    "subject",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={"db_table": "reminder_mark"},
        ),
        migrations.AddConstraint(
            model_name="remindermark",
            constraint=models.UniqueConstraint(fields=("reminder", "day", "time", "state"), name="reminder_mark_once"),
        ),
        migrations.RunSQL(
            forward("reminder") + forward("reminder_mark"), backward("reminder_mark") + backward("reminder")
        ),
    ]
