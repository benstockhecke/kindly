"""
DA-05 (data architecture review 2026-12-08, ADR-0114): a note points only at a share of the same person.

Foreign key checks bypass Row-Level Security, so without this a row of one
person could point at a row of another. Built like core.isolation.subject_key
and same_subject (the SQL is copied here, migrations import no live code,
DA-28): the unique index CONCURRENTLY, the keys NOT VALID and then validated,
so no long lock. Not atomic for that reason.
"""

from django.db import migrations

FORWARD = [
    "CREATE UNIQUE INDEX CONCURRENTLY IF NOT EXISTS share_id_subject ON share (id, subject_id)",
    "ALTER TABLE share ADD CONSTRAINT share_id_subject UNIQUE USING INDEX share_id_subject",
    "ALTER TABLE share_note ADD CONSTRAINT share_note_share_same_subject FOREIGN KEY (share_id, subject_id) "
    "REFERENCES share (id, subject_id) ON DELETE CASCADE NOT VALID",
    "ALTER TABLE share_note VALIDATE CONSTRAINT share_note_share_same_subject",
]

BACKWARD = [
    "ALTER TABLE share_note DROP CONSTRAINT IF EXISTS share_note_share_same_subject",
    "ALTER TABLE share DROP CONSTRAINT IF EXISTS share_id_subject",
]


class Migration(migrations.Migration):
    atomic = False

    dependencies = [("sharing", "0016_database_defaults")]

    operations = [migrations.RunSQL(FORWARD, BACKWARD)]
