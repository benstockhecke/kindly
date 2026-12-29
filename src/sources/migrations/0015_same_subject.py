"""
DA-05 (data architecture review 2026-12-08, ADR-0114): a raw record can be the target of a key that names the person too; an action and an upload point only at a connection or file of the same person.

Foreign key checks bypass Row-Level Security, so without this a row of one
person could point at a row of another. Built like core.isolation.subject_key
and same_subject (the SQL is copied here, migrations import no live code,
DA-28): the unique index CONCURRENTLY, the keys NOT VALID and then validated,
so no long lock. Not atomic for that reason.
"""

from django.db import migrations

FORWARD = [
    "CREATE UNIQUE INDEX CONCURRENTLY IF NOT EXISTS raw_record_id_subject ON raw_record (id, subject_id)",
    "ALTER TABLE raw_record ADD CONSTRAINT raw_record_id_subject UNIQUE USING INDEX raw_record_id_subject",
    "ALTER TABLE source_action ADD CONSTRAINT source_action_connection_same_subject FOREIGN KEY (connection_id, "
    "subject_id) REFERENCES source_connection (id, subject_id) ON DELETE CASCADE NOT VALID",
    "ALTER TABLE source_action VALIDATE CONSTRAINT source_action_connection_same_subject",
    "ALTER TABLE file_upload ADD CONSTRAINT file_upload_blob_same_subject FOREIGN KEY (blob_id, subject_id) "
    "REFERENCES blob (id, subject_id) ON DELETE SET NULL (blob_id) NOT VALID",
    "ALTER TABLE file_upload VALIDATE CONSTRAINT file_upload_blob_same_subject",
]

BACKWARD = [
    "ALTER TABLE file_upload DROP CONSTRAINT IF EXISTS file_upload_blob_same_subject",
    "ALTER TABLE source_action DROP CONSTRAINT IF EXISTS source_action_connection_same_subject",
    "ALTER TABLE raw_record DROP CONSTRAINT IF EXISTS raw_record_id_subject",
]


class Migration(migrations.Migration):
    atomic = False

    dependencies = [("sources", "0014_database_defaults")]

    operations = [migrations.RunSQL(FORWARD, BACKWARD)]
