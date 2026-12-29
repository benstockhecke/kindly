"""
Row-Level Security for sharing (ADR-0014). The database, not only the code,
decides who may read whose data.

* ``share``: the sharing person sees and manages their shares; the reading
  person sees shares to them and may end them; a share addressed to an email
  hash is claimable only by a session that has proven that address
  (``kindly.claim_hmacs``, set by sharing.context.claim_shares).
* ``share_access``: written by the reading person, read by both.
* ``raw_record``: an additional read policy for the web process. A row of
  another subject is visible only while ``kindly.viewing_subject_id`` names
  that subject (sharing.context.viewing) and an active share of that subject
  to the current subject covers the row's area (``data_type_domain``).
  Outside that context nothing changes: only the own rows are visible.
"""

from django.db import migrations

CLAIM_LIST = "string_to_array(NULLIF(current_setting('kindly.claim_hmacs', true), ''), ',')"

FORWARD = [
    """CREATE OR REPLACE FUNCTION kindly_current_viewing_subject_id() RETURNS uuid
       LANGUAGE sql STABLE PARALLEL SAFE
       AS $$ SELECT NULLIF(current_setting('kindly.viewing_subject_id', true), '')::uuid $$""",
    "ALTER TABLE share ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE share FORCE ROW LEVEL SECURITY",
    """CREATE POLICY share_owner ON share
       USING (subject_id = kindly_current_subject_id())
       WITH CHECK (subject_id = kindly_current_subject_id())""",
    """CREATE POLICY share_grantee_read ON share FOR SELECT
       USING (grantee_id = kindly_current_subject_id())""",
    """CREATE POLICY share_grantee_end ON share FOR UPDATE
       USING (grantee_id = kindly_current_subject_id())
       WITH CHECK (grantee_id = kindly_current_subject_id())""",
    f"""CREATE POLICY share_claimable ON share FOR SELECT
       USING (grantee_id IS NULL AND grantee_hmac = ANY({CLAIM_LIST}))""",
    f"""CREATE POLICY share_claim ON share FOR UPDATE
       USING (grantee_id IS NULL AND grantee_hmac = ANY({CLAIM_LIST}))
       WITH CHECK (grantee_id = kindly_current_subject_id())""",
    "ALTER TABLE share_access ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE share_access FORCE ROW LEVEL SECURITY",
    """CREATE POLICY share_access_write ON share_access FOR INSERT
       WITH CHECK (EXISTS (SELECT 1 FROM share s WHERE s.id = share_id AND s.grantee_id = kindly_current_subject_id()))""",
    """CREATE POLICY share_access_read ON share_access FOR SELECT
       USING (EXISTS (SELECT 1 FROM share s WHERE s.id = share_id
                      AND (s.subject_id = kindly_current_subject_id() OR s.grantee_id = kindly_current_subject_id())))""",
    """CREATE POLICY shared_read ON raw_record FOR SELECT TO kindly_web
       USING (
         subject_id = kindly_current_viewing_subject_id()
         AND EXISTS (
           SELECT 1 FROM share s
           WHERE s.subject_id = raw_record.subject_id
             AND s.grantee_id = kindly_current_subject_id()
             AND s.revoked_at IS NULL
             AND (s.valid_until IS NULL OR s.valid_until > now())
             AND EXISTS (SELECT 1 FROM data_type_domain d
                         WHERE d.source = raw_record.source AND d.data_type = raw_record.data_type
                           AND d.domain = ANY(s.domains))))""",
]
BACKWARD = [
    "DROP POLICY IF EXISTS shared_read ON raw_record",
    "DROP POLICY IF EXISTS share_access_read ON share_access",
    "DROP POLICY IF EXISTS share_access_write ON share_access",
    "ALTER TABLE share_access NO FORCE ROW LEVEL SECURITY",
    "ALTER TABLE share_access DISABLE ROW LEVEL SECURITY",
    "DROP POLICY IF EXISTS share_claim ON share",
    "DROP POLICY IF EXISTS share_claimable ON share",
    "DROP POLICY IF EXISTS share_grantee_end ON share",
    "DROP POLICY IF EXISTS share_grantee_read ON share",
    "DROP POLICY IF EXISTS share_owner ON share",
    "ALTER TABLE share NO FORCE ROW LEVEL SECURITY",
    "ALTER TABLE share DISABLE ROW LEVEL SECURITY",
    "DROP FUNCTION IF EXISTS kindly_current_viewing_subject_id()",
]


class Migration(migrations.Migration):
    dependencies = [("sharing", "0001_initial"), ("sources", "0007_logs")]
    operations = [migrations.RunSQL(FORWARD, BACKWARD)]
