"""ADR-0051: notes for the one a person shares with. The person manages
them; the reading person reads those of their active shares."""

import django.db.models.deletion
from django.db import migrations, models

from core.isolation import backward, forward

READ = """CREATE POLICY share_note_reader ON share_note FOR SELECT TO kindly_web
    USING (EXISTS (SELECT 1 FROM share s WHERE s.id = share_note.share_id
      AND s.subject_id = share_note.subject_id
      AND s.grantee_id = kindly_current_subject_id()
      AND s.revoked_at IS NULL AND (s.valid_until IS NULL OR s.valid_until > now())))"""


class Migration(migrations.Migration):
    dependencies = [("sharing", "0011_women_domain")]

    operations = [
        migrations.CreateModel(
            name="ShareNote",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("box", models.JSONField()),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "share",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="sharing.share"
                    ),
                ),
                (
                    "subject",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={"db_table": "share_note"},
        ),
        migrations.RunSQL(
            forward("share_note") + [READ],
            ["DROP POLICY IF EXISTS share_note_reader ON share_note"] + backward("share_note"),
        ),
    ]
