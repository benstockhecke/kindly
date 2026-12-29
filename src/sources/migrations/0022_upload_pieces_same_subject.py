"""
ADR-0160: a piece points only at an upload of the same person (as DA-05, migration 0015): the key names the person
too. Foreign key checks bypass Row-Level Security, so without this a piece of one person could point at another's
upload. Unique index first (CONCURRENTLY), the key NOT VALID and then validated; not atomic for that reason.
"""

from django.db import migrations

FORWARD = [
    "CREATE UNIQUE INDEX CONCURRENTLY IF NOT EXISTS file_upload_id_subject ON file_upload (id, subject_id)",
    "ALTER TABLE file_upload ADD CONSTRAINT file_upload_id_subject UNIQUE USING INDEX file_upload_id_subject",
    "ALTER TABLE blob ADD CONSTRAINT blob_upload_same_subject FOREIGN KEY (upload_id, subject_id) "
    "REFERENCES file_upload (id, subject_id) ON DELETE CASCADE NOT VALID",
    "ALTER TABLE blob VALIDATE CONSTRAINT blob_upload_same_subject",
]

BACKWARD = [
    "ALTER TABLE blob DROP CONSTRAINT IF EXISTS blob_upload_same_subject",
    "ALTER TABLE file_upload DROP CONSTRAINT IF EXISTS file_upload_id_subject",
]


class Migration(migrations.Migration):
    atomic = False

    dependencies = [("sources", "0021_upload_pieces")]

    operations = [migrations.RunSQL(FORWARD, BACKWARD)]
