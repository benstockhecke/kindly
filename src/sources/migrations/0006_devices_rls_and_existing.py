"""
Row-Level Security for source_device (like 0002/0004), and the move of the
device id of existing file-source connections into the device list.

The move runs as the table owner with FORCE switched off for the duration of
this migration's transaction, so it sees all subjects' rows; FORCE is
restored right after.
"""

from django.db import migrations

FILE_SOURCES = "('resmed')"

FORWARD = [
    "ALTER TABLE source_device ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE source_device FORCE ROW LEVEL SECURITY",
    """CREATE POLICY subject_isolation ON source_device
       USING (subject_id = kindly_current_subject_id())
       WITH CHECK (subject_id = kindly_current_subject_id())""",
    """ALTER TABLE source_device ADD CONSTRAINT source_device_connection_same_subject
       FOREIGN KEY (connection_id, subject_id) REFERENCES source_connection (id, subject_id) ON DELETE CASCADE""",
    # Existing connections: their device becomes the first entry of the list.
    "ALTER TABLE source_connection NO FORCE ROW LEVEL SECURITY",
    "ALTER TABLE source_device NO FORCE ROW LEVEL SECURITY",
    "ALTER TABLE file_upload NO FORCE ROW LEVEL SECURITY",
    f"""INSERT INTO source_device (subject_id, connection_id, external_id, label, created_at, last_upload_at)
        SELECT c.subject_id, c.id, c.external_account_id, '', c.created_at,
               (SELECT max(u.finished_at) FROM file_upload u WHERE u.connection_id = c.id AND u.status = 'done')
        FROM source_connection c
        WHERE c.source IN {FILE_SOURCES} AND c.external_account_id <> ''""",
    f"UPDATE source_connection SET external_account_id = '' WHERE source IN {FILE_SOURCES}",
    # Django's foreign keys are checked at commit (deferred); check them now,
    # PostgreSQL refuses ALTER TABLE while such checks are pending.
    "SET CONSTRAINTS ALL IMMEDIATE",
    "ALTER TABLE source_connection FORCE ROW LEVEL SECURITY",
    "ALTER TABLE source_device FORCE ROW LEVEL SECURITY",
    "ALTER TABLE file_upload FORCE ROW LEVEL SECURITY",
]
BACKWARD = [
    "ALTER TABLE source_device DROP CONSTRAINT IF EXISTS source_device_connection_same_subject",
    "DROP POLICY IF EXISTS subject_isolation ON source_device",
    "ALTER TABLE source_device NO FORCE ROW LEVEL SECURITY",
    "ALTER TABLE source_device DISABLE ROW LEVEL SECURITY",
]


class Migration(migrations.Migration):
    dependencies = [("sources", "0005_devices")]
    operations = [migrations.RunSQL(FORWARD, BACKWARD)]
