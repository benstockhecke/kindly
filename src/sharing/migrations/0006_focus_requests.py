"""
ADR-0036: a professional composes their focus and asks for it, the sharing
person approves it.

* ``share.focus``: the approved focus. Only the sharing person changes it
  (the guard trigger now covers this column too).
* ``share_request``: written, changed and withdrawn by the reading person of
  an active share; read and deleted (declined or decided) by the sharing
  person. Nobody else sees it.
"""

import django.db.models.deletion
from django.db import migrations, models

ACTIVE_RECEIVED = """EXISTS (SELECT 1 FROM share s WHERE s.id = share_request.share_id
                     AND s.grantee_id = kindly_current_subject_id() AND s.revoked_at IS NULL
                     AND (s.valid_until IS NULL OR s.valid_until > now()))"""
OWN = """EXISTS (SELECT 1 FROM share s WHERE s.id = share_request.share_id
                 AND s.subject_id = kindly_current_subject_id())"""

GUARD = """CREATE OR REPLACE FUNCTION kindly_share_guard() RETURNS trigger LANGUAGE plpgsql AS $$
       BEGIN
         IF current_user <> 'kindly_owner' AND kindly_current_subject_id() IS DISTINCT FROM OLD.subject_id THEN
           IF (NEW.subject_id, NEW.kind, NEW.label, NEW.role, NEW.domains, NEW.items, NEW.valid_until,
               NEW.token_hash, NEW.code_hash, NEW.grantee_hmac, NEW.consent_version, NEW.focus::text)
              IS DISTINCT FROM
              (OLD.subject_id, OLD.kind, OLD.label, OLD.role, OLD.domains, OLD.items, OLD.valid_until,
               OLD.token_hash, OLD.code_hash, OLD.grantee_hmac, OLD.consent_version, OLD.focus::text)
              OR NEW.failed_attempts < OLD.failed_attempts
              OR (OLD.revoked_at IS NOT NULL AND NEW.revoked_at IS DISTINCT FROM OLD.revoked_at) THEN
             RAISE EXCEPTION 'permission denied: only the sharing person changes a share' USING ERRCODE = '42501';
           END IF;
         END IF;
         RETURN NEW;
       END $$"""
OLD_GUARD = GUARD.replace(", NEW.focus::text)", ")").replace(", OLD.focus::text)", ")")

FORWARD = [
    GUARD,
    "ALTER TABLE share_request ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE share_request FORCE ROW LEVEL SECURITY",
    f"""CREATE POLICY share_request_asker ON share_request
       USING ({ACTIVE_RECEIVED}) WITH CHECK ({ACTIVE_RECEIVED})""",
    f"CREATE POLICY share_request_owner_read ON share_request FOR SELECT USING ({OWN})",
    f"CREATE POLICY share_request_owner_decide ON share_request FOR DELETE USING ({OWN})",
]
BACKWARD = [
    "DROP POLICY IF EXISTS share_request_owner_decide ON share_request",
    "DROP POLICY IF EXISTS share_request_owner_read ON share_request",
    "DROP POLICY IF EXISTS share_request_asker ON share_request",
    OLD_GUARD,
]


class Migration(migrations.Migration):
    dependencies = [("sharing", "0005_guest_links")]

    operations = [
        migrations.AddField(model_name="share", name="focus", field=models.JSONField(blank=True, default=list)),
        migrations.CreateModel(
            name="ShareRequest",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("focus", models.JSONField(default=list)),
                ("created_at", models.DateTimeField(auto_now=True)),
                (
                    "share",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="sharing.share"
                    ),
                ),
            ],
            options={"db_table": "share_request"},
        ),
        migrations.RunSQL(FORWARD, BACKWARD),
    ]
