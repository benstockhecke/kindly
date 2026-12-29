"""
Row-Level Security for the linking choice and the person's decisions
(ADR-0016), like the rest of the model:

* linking_choice: only the subject's own rows.
* Shared reading of both, inside the explicit viewing context and only for
  active shares that contain the kind's area ("sleep", "training"): who may
  see someone's nights sees them grouped the way that person chose.
"""

from django.db import migrations

ACTIVE_SHARE = """
    s.subject_id = {table}.subject_id
    AND s.grantee_id = kindly_current_subject_id()
    AND s.revoked_at IS NULL
    AND (s.valid_until IS NULL OR s.valid_until > now())"""

FORWARD = [
    "ALTER TABLE linking_choice ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE linking_choice FORCE ROW LEVEL SECURITY",
    """CREATE POLICY subject_isolation ON linking_choice
       USING (subject_id = kindly_current_subject_id())
       WITH CHECK (subject_id = kindly_current_subject_id())""",
]
BACKWARD = [
    "DROP POLICY IF EXISTS subject_isolation ON linking_choice",
    "ALTER TABLE linking_choice NO FORCE ROW LEVEL SECURITY",
    "ALTER TABLE linking_choice DISABLE ROW LEVEL SECURITY",
]
for table in ["linking_choice", "episode_link"]:
    FORWARD.append(
        f"""CREATE POLICY shared_read ON {table} FOR SELECT TO kindly_web
            USING (subject_id = kindly_current_viewing_subject_id() AND EXISTS (
              SELECT 1 FROM share s WHERE {ACTIVE_SHARE.format(table=table)} AND {table}.kind = ANY(s.domains)))"""
    )
    BACKWARD.insert(0, f"DROP POLICY IF EXISTS shared_read ON {table}")


class Migration(migrations.Migration):
    dependencies = [("health", "0003_linking_choice"), ("sharing", "0003_alter_share_domains")]
    operations = [migrations.RunSQL(FORWARD, BACKWARD)]
