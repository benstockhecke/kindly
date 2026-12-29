"""
Row-Level Security for the file tables (ADR-0011), like 0002 for the others.

The worker may find uploads waiting for it across subjects (metadata only:
id, subject, status, times); everything else only in the subject's context.
"""

from django.db import migrations

TABLES = ["blob", "blob_chunk", "file_upload", "raw_file"]

FORWARD, BACKWARD = [], []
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
    """CREATE POLICY worker_pending ON file_upload FOR SELECT TO kindly_worker
       USING (status IN ('receiving', 'uploaded', 'processing'))""",
    # A row's subject always matches the subject of what it points to.
    """ALTER TABLE file_upload ADD CONSTRAINT file_upload_connection_same_subject
       FOREIGN KEY (connection_id, subject_id) REFERENCES source_connection (id, subject_id) ON DELETE CASCADE""",
    "ALTER TABLE blob ADD CONSTRAINT blob_id_subject UNIQUE (id, subject_id)",
    """ALTER TABLE blob_chunk ADD CONSTRAINT blob_chunk_blob_same_subject
       FOREIGN KEY (blob_id, subject_id) REFERENCES blob (id, subject_id) ON DELETE CASCADE""",
    """ALTER TABLE raw_file ADD CONSTRAINT raw_file_blob_same_subject
       FOREIGN KEY (blob_id, subject_id) REFERENCES blob (id, subject_id) ON DELETE CASCADE""",
]
BACKWARD = [
    "ALTER TABLE raw_file DROP CONSTRAINT IF EXISTS raw_file_blob_same_subject",
    "ALTER TABLE blob_chunk DROP CONSTRAINT IF EXISTS blob_chunk_blob_same_subject",
    "ALTER TABLE blob DROP CONSTRAINT IF EXISTS blob_id_subject",
    "ALTER TABLE file_upload DROP CONSTRAINT IF EXISTS file_upload_connection_same_subject",
    "DROP POLICY IF EXISTS worker_pending ON file_upload",
] + BACKWARD


class Migration(migrations.Migration):
    dependencies = [("sources", "0003_files")]
    operations = [migrations.RunSQL(FORWARD, BACKWARD)]
