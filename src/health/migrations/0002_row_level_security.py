"""
Row-Level Security for the common model (ADR-0015), like the raw data.

* observation, episode, episode_link: only the subject's own rows.
* Shared reading (ADR-0014): like raw_record, inside the explicit viewing
  context and only for active shares whose areas meet the concept's areas.
* The web process writes the model and the raw data only for kindly's own
  entries (source "kindly"): restrictive policies, so no other policy can
  widen that. It never rewrites raw data (no UPDATE grant on the content,
  only on the translation bookkeeping). Imported data: worker only.
* The owner role (migrate, housekeeping) may list the pseudonyms, nothing
  else about them, to recompute the model after a mapper changed.
"""

from django.db import migrations

ACTIVE_SHARE = """
    s.subject_id = {table}.subject_id
    AND s.grantee_id = kindly_current_subject_id()
    AND s.revoked_at IS NULL
    AND (s.valid_until IS NULL OR s.valid_until > now())"""

FORWARD, BACKWARD = [], []
for table in ["observation", "episode", "episode_link"]:
    FORWARD += [
        f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
        f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
        f"""CREATE POLICY subject_isolation ON {table}
            USING (subject_id = kindly_current_subject_id())
            WITH CHECK (subject_id = kindly_current_subject_id())""",
    ]
    BACKWARD += [
        f"DROP POLICY IF EXISTS subject_isolation ON {table}",
        f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY",
        f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY",
    ]

for table, column in [("observation", "concept"), ("episode", "kind")]:
    FORWARD += [
        f"""CREATE POLICY shared_read ON {table} FOR SELECT TO kindly_web
            USING (subject_id = kindly_current_viewing_subject_id() AND EXISTS (
              SELECT 1 FROM share s JOIN concept c ON c.code = {table}.{column}
              WHERE {ACTIVE_SHARE.format(table=table)} AND c.domains && s.domains))""",
        f"""CREATE POLICY web_own_entries_insert ON {table} AS RESTRICTIVE FOR INSERT TO kindly_web
            WITH CHECK (source = 'kindly')""",
        f"""CREATE POLICY web_own_entries_delete ON {table} AS RESTRICTIVE FOR DELETE TO kindly_web
            USING (source = 'kindly')""",
    ]
    BACKWARD = [
        f"DROP POLICY IF EXISTS web_own_entries_delete ON {table}",
        f"DROP POLICY IF EXISTS web_own_entries_insert ON {table}",
        f"DROP POLICY IF EXISTS shared_read ON {table}",
    ] + BACKWARD

FORWARD += [
    """CREATE POLICY web_own_entries_insert ON raw_record AS RESTRICTIVE FOR INSERT TO kindly_web
       WITH CHECK (source = 'kindly')""",
    """CREATE POLICY web_own_entries_update ON raw_record AS RESTRICTIVE FOR UPDATE TO kindly_web
       USING (source = 'kindly') WITH CHECK (source = 'kindly')""",
    "CREATE POLICY owner_list ON subject FOR SELECT TO kindly_owner USING (true)",
]
BACKWARD = [
    "DROP POLICY IF EXISTS owner_list ON subject",
    "DROP POLICY IF EXISTS web_own_entries_update ON raw_record",
    "DROP POLICY IF EXISTS web_own_entries_insert ON raw_record",
] + BACKWARD


class Migration(migrations.Migration):
    dependencies = [("health", "0001_initial"), ("sharing", "0002_row_level_security")]
    operations = [migrations.RunSQL(FORWARD, BACKWARD)]
