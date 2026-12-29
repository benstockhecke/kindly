"""
DA-01 (data architecture review 2026-12-08, ADR-0113): the personal data
export as a file the worker builds. Only the person's own rows (RLS); the
worker finds pending and expired exports across persons (nothing but their
state), the housekeeping finds finished ones to send the notice. A chunk
always belongs to an export of the same person (composite foreign key,
ADR-0006).
"""

import uuid

import django.db.models.deletion
from django.db import migrations, models


FORWARD = []
for table in ("export_file", "export_chunk"):
    FORWARD += [
        f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
        f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
        f"""CREATE POLICY subject_isolation ON {table}
            USING (subject_id = kindly_current_subject_id())
            WITH CHECK (subject_id = kindly_current_subject_id())""",
    ]
FORWARD += [
    "ALTER TABLE export_file ADD CONSTRAINT export_file_id_subject UNIQUE (id, subject_id)",
    """ALTER TABLE export_chunk ADD CONSTRAINT export_chunk_same_subject FOREIGN KEY (export_id, subject_id)
       REFERENCES export_file (id, subject_id) ON DELETE CASCADE""",
    """CREATE POLICY worker_pending ON export_file FOR SELECT TO kindly_worker
       USING (status = 'pending' OR expires_at < now())""",
    # The new row of the UPDATE must stay visible, so reading covers every finished export
    # (its state only: the key is encrypted with the key for notes, which the owner has not).
    """CREATE POLICY owner_notify ON export_file FOR SELECT TO kindly_owner
       USING (status = 'done')""",
    """CREATE POLICY owner_notify_mark ON export_file FOR UPDATE TO kindly_owner
       USING (status = 'done' AND notified_at IS NULL) WITH CHECK (status = 'done')""",
]
BACKWARD = [
    "DROP POLICY IF EXISTS owner_notify_mark ON export_file",
    "DROP POLICY IF EXISTS owner_notify ON export_file",
    "DROP POLICY IF EXISTS worker_pending ON export_file",
    "ALTER TABLE export_chunk DROP CONSTRAINT IF EXISTS export_chunk_same_subject",
    "ALTER TABLE export_file DROP CONSTRAINT IF EXISTS export_file_id_subject",
]
for table in ("export_chunk", "export_file"):
    BACKWARD += [
        f"DROP POLICY IF EXISTS subject_isolation ON {table}",
        f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY",
        f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY",
    ]


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0004_job"),
    ]

    operations = [
        migrations.CreateModel(
            name="ExportFile",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("uid", models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("pending", "pending"),
                            ("running", "running"),
                            ("done", "done"),
                            ("failed", "failed"),
                        ],
                        default="pending",
                        max_length=10,
                    ),
                ),
                ("key_box", models.JSONField()),
                ("account", models.BinaryField()),
                ("size", models.BigIntegerField(default=0)),
                ("chunks", models.IntegerField(default=0)),
                ("error", models.CharField(blank=True, default="", max_length=100)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("finished_at", models.DateTimeField(blank=True, null=True)),
                ("expires_at", models.DateTimeField(blank=True, null=True)),
                ("notified_at", models.DateTimeField(blank=True, null=True)),
                (
                    "subject",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={"db_table": "export_file"},
        ),
        migrations.CreateModel(
            name="ExportChunk",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("seq", models.IntegerField()),
                ("ciphertext", models.BinaryField()),
                (
                    "export",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.exportfile"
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
                "db_table": "export_chunk",
                "constraints": [models.UniqueConstraint(fields=("export", "seq"), name="export_chunk_seq")],
            },
        ),
        migrations.RunSQL(FORWARD, BACKWARD),
    ]
