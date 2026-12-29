"""
Row-Level Security for all source tables (ADR-0006).

* ENABLE + FORCE: the policies apply to every role, including the table
  owner (and therefore the tests). Only superusers bypass them, and the
  application never uses one.
* One policy per table: a row is visible and writable only if its subject_id
  is the pseudonym in the current context (kindly_current_subject_id(),
  core 0001; ADR-0008).
* Two extra read-only policies let the worker find work across subjects. They
  only expose scheduling metadata, never health data or credentials.
* Composite foreign keys make sure a row's subject_id always matches the
  subject of its connection, so no row can point at another person's
  connection.
"""

from django.db import migrations

TABLES = ["source_connection", "source_credential", "sync_state", "import_run", "raw_record"]

FORWARD = []
BACKWARD = []
for table in TABLES:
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

FORWARD += [
    # Which data types are due, for all subjects (no data, only the schedule).
    """CREATE POLICY worker_schedule ON sync_state FOR SELECT TO kindly_worker
       USING (true)""",
    # New connections waiting for verification.
    """CREATE POLICY worker_pending ON source_connection FOR SELECT TO kindly_worker
       USING (status = 'pending')""",
]
BACKWARD = [
    "DROP POLICY IF EXISTS worker_schedule ON sync_state",
    "DROP POLICY IF EXISTS worker_pending ON source_connection",
] + BACKWARD

for table in ["source_credential", "sync_state", "import_run"]:
    FORWARD.append(
        f"""ALTER TABLE {table} ADD CONSTRAINT {table}_connection_same_subject
            FOREIGN KEY (connection_id, subject_id) REFERENCES source_connection (id, subject_id)
            ON DELETE CASCADE"""
    )
    BACKWARD.insert(0, f"ALTER TABLE {table} DROP CONSTRAINT IF EXISTS {table}_connection_same_subject")


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0002_subject"),
        ("sources", "0001_initial"),
    ]
    operations = [migrations.RunSQL(FORWARD, BACKWARD)]
