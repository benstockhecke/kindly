"""
DA-05 (data architecture review 2026-12-08, ADR-0114): a mark points only at a reminder of the same person.

Foreign key checks bypass Row-Level Security, so without this a row of one
person could point at a row of another. Built like core.isolation.subject_key
and same_subject (the SQL is copied here, migrations import no live code,
DA-28): the unique index CONCURRENTLY, the keys NOT VALID and then validated,
so no long lock. Not atomic for that reason.
"""

from django.db import migrations

FORWARD = [
    "CREATE UNIQUE INDEX CONCURRENTLY IF NOT EXISTS reminder_id_subject ON reminder (id, subject_id)",
    "ALTER TABLE reminder ADD CONSTRAINT reminder_id_subject UNIQUE USING INDEX reminder_id_subject",
    "ALTER TABLE reminder_mark ADD CONSTRAINT reminder_mark_reminder_same_subject FOREIGN KEY (reminder_id, "
    "subject_id) REFERENCES reminder (id, subject_id) ON DELETE CASCADE NOT VALID",
    "ALTER TABLE reminder_mark VALIDATE CONSTRAINT reminder_mark_reminder_same_subject",
]

BACKWARD = [
    "ALTER TABLE reminder_mark DROP CONSTRAINT IF EXISTS reminder_mark_reminder_same_subject",
    "ALTER TABLE reminder DROP CONSTRAINT IF EXISTS reminder_id_subject",
]


class Migration(migrations.Migration):
    atomic = False

    dependencies = [("reminders", "0003_database_defaults")]

    operations = [migrations.RunSQL(FORWARD, BACKWARD)]
