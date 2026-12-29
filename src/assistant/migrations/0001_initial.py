"""The assistant (ADR-0083): settings, chat and memory of each person, with
Row-Level Security like all health data. The assistant process (database
role kindly_worker) finds waiting answers across people, and may remove
chat older than 90 days and mark answers left running by a stopped process."""

import uuid

import django.db.models.deletion
from django.db import migrations, models

from core.isolation import backward, forward

TABLES = ("assistant_settings", "assistant_message", "assistant_memory")
WORKER = [
    """CREATE POLICY worker_pending ON assistant_message FOR SELECT TO kindly_worker
       USING (status = 'pending' AND role = 'assistant')""",
    """CREATE POLICY worker_old ON assistant_message FOR SELECT TO kindly_worker
       USING (created_at < now() - interval '90 days')""",
    """CREATE POLICY worker_old_delete ON assistant_message FOR DELETE TO kindly_worker
       USING (created_at < now() - interval '90 days')""",
    """CREATE POLICY worker_stale ON assistant_message FOR SELECT TO kindly_worker
       USING (status = 'running' AND updated_at < now() - interval '10 minutes')""",
    """CREATE POLICY worker_stale_update ON assistant_message FOR UPDATE TO kindly_worker
       USING (status = 'running' AND updated_at < now() - interval '10 minutes')
       WITH CHECK (status = 'error')""",
]
WORKER_BACK = [
    f"DROP POLICY IF EXISTS {name} ON assistant_message"
    for name in ("worker_pending", "worker_old", "worker_old_delete", "worker_stale", "worker_stale_update")
]


class Migration(migrations.Migration):
    initial = True
    dependencies = [("core", "0003_pwned")]

    operations = [
        migrations.CreateModel(
            name="AssistantSettings",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("provider", models.CharField(default="anthropic", max_length=20)),
                ("model", models.CharField(blank=True, default="", max_length=80)),
                ("areas", models.JSONField(default=list)),
                ("proactive", models.BooleanField(default=True)),
                ("key_id", models.CharField(blank=True, default="", max_length=64)),
                ("ciphertext", models.BinaryField(null=True)),
                ("key_hint", models.CharField(blank=True, default="", max_length=8)),
                ("key_status", models.CharField(blank=True, default="", max_length=20)),
                ("key_set", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "subject",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={"db_table": "assistant_settings"},
        ),
        migrations.CreateModel(
            name="Message",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("uid", models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
                ("role", models.CharField(max_length=12)),
                ("kind", models.CharField(blank=True, default="", max_length=12)),
                ("status", models.CharField(default="done", max_length=12)),
                ("box", models.JSONField(default=dict)),
                ("error", models.CharField(blank=True, default="", max_length=40)),
                ("seen", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "subject",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={
                "db_table": "assistant_message",
                "indexes": [
                    models.Index(fields=["subject", "created_at"], name="assistant_m_subject_e0e92b_idx"),
                    models.Index(fields=["status"], name="assistant_m_status_6e88ea_idx"),
                ],
            },
        ),
        migrations.CreateModel(
            name="Memory",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("uid", models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
                ("box", models.JSONField(default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "subject",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={"db_table": "assistant_memory"},
        ),
        migrations.RunSQL(
            [s for t in TABLES for s in forward(t)] + WORKER, WORKER_BACK + [s for t in TABLES for s in backward(t)]
        ),
    ]
