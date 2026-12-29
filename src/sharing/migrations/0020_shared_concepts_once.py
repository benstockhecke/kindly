"""
DA-12 / ZUG-05 c (data architecture review 2026-12-08, ADR-0115): the
professional start page read every shared value through a policy that
checked the share once per row (a correlated subplan). Now the codes a
viewer may see of the viewed person are computed once per query
(``kindly_shared_concepts()`` inside ``(SELECT …)``: an InitPlan), and each
row only compares its code. Same rule as before (ADR-0037: an area is shared
whole, or only with chosen values); the same for guests with a link.

The function runs with the caller's rights: the share rows are visible to
their recipient anyway (policy share_grantee_read).
"""

from django.db import migrations

FUNCTION = """CREATE OR REPLACE FUNCTION kindly_shared_concepts() RETURNS text[]
    LANGUAGE sql STABLE PARALLEL SAFE AS $$
      SELECT coalesce(array_agg(DISTINCT c.code), '{}') FROM share s JOIN concept c ON EXISTS (
        SELECT 1 FROM unnest(c.domains) AS a(d)
         WHERE a.d = ANY(s.domains) AND (NOT a.d = ANY(s.limited_domains) OR c.code = ANY(s.only_values)))
       WHERE s.subject_id = kindly_current_viewing_subject_id()
         AND s.grantee_id = kindly_current_subject_id()
         AND s.revoked_at IS NULL
         AND (s.valid_until IS NULL OR s.valid_until > now())
    $$"""

GUEST_FUNCTION = """CREATE OR REPLACE FUNCTION kindly_guest_concepts() RETURNS text[]
    LANGUAGE sql STABLE PARALLEL SAFE AS $$
      SELECT coalesce(array_agg(DISTINCT c.code), '{}') FROM share s JOIN concept c ON EXISTS (
        SELECT 1 FROM unnest(c.domains) AS a(d)
         WHERE a.d = ANY(s.domains) AND (NOT a.d = ANY(s.limited_domains) OR c.code = ANY(s.only_values)))
       WHERE s.id = kindly_current_guest_share_id()
         AND s.kind = 'link'
         AND s.subject_id = kindly_current_viewing_subject_id()
         AND s.revoked_at IS NULL
         AND s.valid_until > now()
         AND s.failed_attempts < 10
         AND s.token_hash = NULLIF(current_setting('kindly.link_token', true), '')
    $$"""

NEW = [
    """CREATE POLICY shared_read ON observation FOR SELECT TO kindly_web
       USING (subject_id = kindly_current_viewing_subject_id() AND concept = ANY ((SELECT kindly_shared_concepts())::text[]))""",
    """CREATE POLICY shared_read ON episode FOR SELECT TO kindly_web
       USING (subject_id = kindly_current_viewing_subject_id() AND kind = ANY ((SELECT kindly_shared_concepts())::text[]))""",
    """CREATE POLICY guest_read ON observation FOR SELECT TO kindly_web
       USING (subject_id = kindly_current_viewing_subject_id() AND concept = ANY ((SELECT kindly_guest_concepts())::text[]))""",
    """CREATE POLICY guest_read ON episode FOR SELECT TO kindly_web
       USING (subject_id = kindly_current_viewing_subject_id() AND kind = ANY ((SELECT kindly_guest_concepts())::text[]))""",
]
OLD = [
    f"""CREATE POLICY shared_read ON {table} FOR SELECT TO kindly_web
        USING (subject_id = kindly_current_viewing_subject_id() AND EXISTS (
          SELECT 1 FROM share s JOIN concept c ON c.code = {table}.{column}
          WHERE s.subject_id = {table}.subject_id
            AND s.grantee_id = kindly_current_subject_id()
            AND s.revoked_at IS NULL
            AND (s.valid_until IS NULL OR s.valid_until > now())
            AND EXISTS (SELECT 1 FROM unnest(c.domains) AS a(d)
                 WHERE a.d = ANY(s.domains) AND (NOT a.d = ANY(s.limited_domains) OR c.code = ANY(s.only_values)))))"""
    for table, column in [("observation", "concept"), ("episode", "kind")]
] + [
    f"""CREATE POLICY guest_read ON {table} FOR SELECT TO kindly_web
        USING (subject_id = kindly_current_viewing_subject_id() AND EXISTS (
          SELECT 1 FROM share s JOIN concept c ON c.code = {table}.{column}
          WHERE s.id = kindly_current_guest_share_id()
            AND s.kind = 'link'
            AND s.subject_id = {table}.subject_id
            AND s.revoked_at IS NULL
            AND s.valid_until > now()
            AND s.failed_attempts < 10
            AND s.token_hash = NULLIF(current_setting('kindly.link_token', true), '')
            AND EXISTS (SELECT 1 FROM unnest(c.domains) AS a(d)
                 WHERE a.d = ANY(s.domains) AND (NOT a.d = ANY(s.limited_domains) OR c.code = ANY(s.only_values)))))"""
    for table, column in [("observation", "concept"), ("episode", "kind")]
]
DROP = [
    f"DROP POLICY IF EXISTS {name} ON {table}"
    for table in ("observation", "episode")
    for name in ("shared_read", "guest_read")
]


class Migration(migrations.Migration):
    dependencies = [("sharing", "0019_grantee_kept")]

    operations = [
        migrations.RunSQL(
            [FUNCTION, GUEST_FUNCTION, *DROP, *NEW],
            [
                *DROP,
                *OLD,
                "DROP FUNCTION IF EXISTS kindly_shared_concepts()",
                "DROP FUNCTION IF EXISTS kindly_guest_concepts()",
            ],
        ),
    ]
