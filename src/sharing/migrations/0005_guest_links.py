"""
Row-Level Security for links with an access code (ADR-0033). A guest has
no account and no pseudonym, so the database decides by two settings of
the request, set only by sharing.context.guest_viewing after the access
code was checked:

* ``kindly.link_token``: the sha256 of the token in the link. Only with it
  is the share row visible at all (to check the code and count wrong ones).
* ``kindly.guest_share_id``: the share whose data may be read, together
  with ``kindly.viewing_subject_id`` (the person who shares).

Data rows are readable only while the link is active (not ended, not
expired, not locked) and only for its areas, like shares to an account.
"""

from django.db import migrations

ACTIVE_LINK = """
    s.id = kindly_current_guest_share_id()
    AND s.kind = 'link'
    AND s.subject_id = {table}.subject_id
    AND s.revoked_at IS NULL
    AND s.valid_until > now()
    AND s.failed_attempts < 10
    AND s.token_hash = NULLIF(current_setting('kindly.link_token', true), '')"""

FORWARD = [
    """CREATE OR REPLACE FUNCTION kindly_current_guest_share_id() RETURNS bigint
       LANGUAGE sql STABLE PARALLEL SAFE
       AS $$ SELECT NULLIF(current_setting('kindly.guest_share_id', true), '')::bigint $$""",
    """CREATE POLICY share_link_lookup ON share FOR SELECT TO kindly_web
       USING (kind = 'link' AND token_hash <> '' AND token_hash = NULLIF(current_setting('kindly.link_token', true), ''))""",
    """CREATE POLICY share_link_attempt ON share FOR UPDATE TO kindly_web
       USING (kind = 'link' AND token_hash <> '' AND token_hash = NULLIF(current_setting('kindly.link_token', true), ''))
       WITH CHECK (kind = 'link')""",
    f"""CREATE POLICY share_access_guest_write ON share_access FOR INSERT TO kindly_web
       WITH CHECK (EXISTS (SELECT 1 FROM share s WHERE s.id = share_id AND {ACTIVE_LINK.format(table="s")}))""",
    """CREATE POLICY share_access_guest_read ON share_access FOR SELECT TO kindly_web
       USING (share_id = kindly_current_guest_share_id())""",
    f"""CREATE POLICY guest_read ON raw_record FOR SELECT TO kindly_web
       USING (subject_id = kindly_current_viewing_subject_id() AND EXISTS (
         SELECT 1 FROM share s WHERE {ACTIVE_LINK.format(table="raw_record")}
           AND EXISTS (SELECT 1 FROM data_type_domain d WHERE d.source = raw_record.source
                       AND d.data_type = raw_record.data_type AND d.domain = ANY(s.domains))))""",
]
# Whoever is not the sharing person (the reading person ending a share, a
# guest counting a wrong code, a claim) may change only what is theirs to
# change; the column grants alone cannot tell the sharing person from the
# reading person.
FORWARD += [
    """CREATE OR REPLACE FUNCTION kindly_share_guard() RETURNS trigger LANGUAGE plpgsql AS $$
       BEGIN
         IF current_user <> 'kindly_owner' AND kindly_current_subject_id() IS DISTINCT FROM OLD.subject_id THEN
           IF (NEW.subject_id, NEW.kind, NEW.label, NEW.role, NEW.domains, NEW.items, NEW.valid_until,
               NEW.token_hash, NEW.code_hash, NEW.grantee_hmac, NEW.consent_version)
              IS DISTINCT FROM
              (OLD.subject_id, OLD.kind, OLD.label, OLD.role, OLD.domains, OLD.items, OLD.valid_until,
               OLD.token_hash, OLD.code_hash, OLD.grantee_hmac, OLD.consent_version)
              OR NEW.failed_attempts < OLD.failed_attempts
              OR (OLD.revoked_at IS NOT NULL AND NEW.revoked_at IS DISTINCT FROM OLD.revoked_at) THEN
             RAISE EXCEPTION 'permission denied: only the sharing person changes a share' USING ERRCODE = '42501';
           END IF;
         END IF;
         RETURN NEW;
       END $$""",
    """CREATE TRIGGER share_guard BEFORE UPDATE ON share FOR EACH ROW EXECUTE FUNCTION kindly_share_guard()""",
]
for table, column in [("observation", "concept"), ("episode", "kind")]:
    FORWARD.append(
        f"""CREATE POLICY guest_read ON {table} FOR SELECT TO kindly_web
           USING (subject_id = kindly_current_viewing_subject_id() AND EXISTS (
             SELECT 1 FROM share s JOIN concept c ON c.code = {table}.{column}
             WHERE {ACTIVE_LINK.format(table=table)} AND c.domains && s.domains))"""
    )

BACKWARD = [
    "DROP TRIGGER IF EXISTS share_guard ON share",
    "DROP FUNCTION IF EXISTS kindly_share_guard()",
    "DROP POLICY IF EXISTS guest_read ON episode",
    "DROP POLICY IF EXISTS guest_read ON observation",
    "DROP POLICY IF EXISTS guest_read ON raw_record",
    "DROP POLICY IF EXISTS share_access_guest_read ON share_access",
    "DROP POLICY IF EXISTS share_access_guest_write ON share_access",
    "DROP POLICY IF EXISTS share_link_attempt ON share",
    "DROP POLICY IF EXISTS share_link_lookup ON share",
    "DROP FUNCTION IF EXISTS kindly_current_guest_share_id()",
]


class Migration(migrations.Migration):
    dependencies = [
        ("sharing", "0004_share_kinds"),
        ("health", "0007_sourcepriority"),
    ]

    operations = [migrations.RunSQL(FORWARD, BACKWARD)]
