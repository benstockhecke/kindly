"""ADR-0149: messages between a person and a professional they share with.

The person (owner of the rows, as for every table: ``subject_isolation``) reads, writes and deletes their
conversation. The professional, while the share is active, reads it, writes as "grantee" and sets "read" on what
the person wrote. Nobody changes a message afterwards (trigger)."""

import uuid

import django.db.models.deletion
from django.db import migrations, models

from core.isolation import backward, forward, same_subject

ACTIVE = """EXISTS (SELECT 1 FROM share s WHERE s.id = share_message.share_id
      AND s.subject_id = share_message.subject_id
      AND s.grantee_id = kindly_current_subject_id()
      AND s.kind = 'account'
      AND s.revoked_at IS NULL AND (s.valid_until IS NULL OR s.valid_until > now()))"""
POLICIES = [
    f"CREATE POLICY share_message_grantee_read ON share_message FOR SELECT TO kindly_web USING ({ACTIVE})",
    f"""CREATE POLICY share_message_grantee_write ON share_message FOR INSERT TO kindly_web
        WITH CHECK (sender = 'grantee' AND {ACTIVE}
          AND NOT (SELECT s.messages_off FROM share s WHERE s.id = share_message.share_id))""",
    f"""CREATE POLICY share_message_grantee_mark ON share_message FOR UPDATE TO kindly_web
        USING (sender = 'person' AND {ACTIVE}) WITH CHECK (sender = 'person' AND {ACTIVE})""",
]
IMMUTABLE = """
CREATE OR REPLACE FUNCTION kindly_message_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.box IS DISTINCT FROM OLD.box OR NEW.sender IS DISTINCT FROM OLD.sender
     OR NEW.subject_id IS DISTINCT FROM OLD.subject_id OR NEW.share_id IS DISTINCT FROM OLD.share_id
     OR NEW.uid IS DISTINCT FROM OLD.uid OR NEW.created_at IS DISTINCT FROM OLD.created_at THEN
    RAISE EXCEPTION 'a message is not changed after it was written (ADR-0149)';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER share_message_immutable BEFORE UPDATE ON share_message
  FOR EACH ROW EXECUTE FUNCTION kindly_message_immutable();
"""
SAME, SAME_BACK = same_subject("share_message", "share_id", "share")


class Migration(migrations.Migration):
    dependencies = [("sharing", "0024_glucose_area"), ("core", "0015_ops_event")]

    operations = [
        migrations.AddField(
            model_name="share", name="messages_off", field=models.BooleanField(db_default=False, default=False)
        ),
        migrations.CreateModel(
            name="Message",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("uid", models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
                ("sender", models.CharField(choices=[("person", "person"), ("grantee", "grantee")], max_length=8)),
                ("box", models.JSONField()),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("read_at", models.DateTimeField(blank=True, null=True)),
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
            options={
                "db_table": "share_message",
                "indexes": [
                    models.Index(fields=["share", "-created_at"], name="share_message_share"),
                    models.Index(fields=["subject", "sender", "read_at"], name="share_message_unread"),
                ],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("sender__in", ["person", "grantee"])), name="share_message_sender"
                    )
                ],
            },
        ),
        migrations.RunSQL(
            forward("share_message") + POLICIES + [IMMUTABLE] + SAME,
            SAME_BACK
            + [
                "DROP TRIGGER IF EXISTS share_message_immutable ON share_message",
                "DROP FUNCTION IF EXISTS kindly_message_immutable()",
            ]
            + [
                f"DROP POLICY IF EXISTS {n} ON share_message"
                for n in ("share_message_grantee_read", "share_message_grantee_write", "share_message_grantee_mark")
            ]
            + backward("share_message"),
        ),
    ]
