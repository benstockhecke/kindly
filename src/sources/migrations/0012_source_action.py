"""ADR-0056: actions at a source, asked by the person, done by the worker."""

import django.db.models.deletion
from django.db import migrations, models

from core.isolation import backward, forward

PENDING = """CREATE POLICY worker_pending ON source_action FOR SELECT TO kindly_worker
    USING (status = 'pending')"""


class Migration(migrations.Migration):
    dependencies = [("sources", "0011_switched_off")]

    operations = [
        migrations.CreateModel(
            name="SourceAction",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("kind", models.CharField(max_length=30)),
                ("ref", models.CharField(blank=True, default="", max_length=64)),
                ("payload", models.JSONField(default=dict)),
                (
                    "status",
                    models.CharField(
                        default="pending",
                        max_length=10,
                        choices=[("pending", "waiting"), ("done", "done"), ("failed", "failed")],
                    ),
                ),
                ("result", models.JSONField(blank=True, default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("done_at", models.DateTimeField(blank=True, null=True)),
                (
                    "connection",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="sources.sourceconnection"
                    ),
                ),
                (
                    "subject",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={"db_table": "source_action"},
        ),
        migrations.RunSQL(
            forward("source_action") + [PENDING],
            ["DROP POLICY IF EXISTS worker_pending ON source_action"] + backward("source_action"),
        ),
    ]
