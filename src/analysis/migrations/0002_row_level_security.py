"""
Row-Level Security for the analysis data basis and the orders (ADR-0017):
only the subject's own rows, like all health data. The worker may find
waiting or interrupted orders across subjects (which order, whose; nothing
else), as for uploads (sources 0004).
"""

from django.db import migrations

FORWARD, BACKWARD = [], []
for table in ["feature_value", "analysis_run"]:
    FORWARD += [
        f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
        f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
        f"""CREATE POLICY subject_isolation ON {table}
            USING (subject_id = kindly_current_subject_id())
            WITH CHECK (subject_id = kindly_current_subject_id())""",
    ]
    BACKWARD = [
        f"DROP POLICY IF EXISTS subject_isolation ON {table}",
        f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY",
        f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY",
    ] + BACKWARD

FORWARD.append("""CREATE POLICY worker_pending ON analysis_run FOR SELECT TO kindly_worker
    USING (status IN ('queued', 'running'))""")
BACKWARD.insert(0, "DROP POLICY IF EXISTS worker_pending ON analysis_run")


class Migration(migrations.Migration):
    dependencies = [("analysis", "0001_initial"), ("health", "0004_linking_security")]
    operations = [migrations.RunSQL(FORWARD, BACKWARD)]
