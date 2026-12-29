"""
DA-05 (data architecture review 2026-12-08, ADR-0114): intakes, photos and lookups point only at a medication of the same person.

Foreign key checks bypass Row-Level Security, so without this a row of one
person could point at a row of another. Built like core.isolation.subject_key
and same_subject (the SQL is copied here, migrations import no live code,
DA-28): the unique index CONCURRENTLY, the keys NOT VALID and then validated,
so no long lock. Not atomic for that reason.
"""

from django.db import migrations

FORWARD = [
    "CREATE UNIQUE INDEX CONCURRENTLY IF NOT EXISTS meds_medication_id_subject ON meds_medication (id, subject_id)",
    "ALTER TABLE meds_medication ADD CONSTRAINT meds_medication_id_subject UNIQUE USING INDEX "
    "meds_medication_id_subject",
    "ALTER TABLE meds_event ADD CONSTRAINT meds_event_medication_same_subject FOREIGN KEY (medication_id, "
    "subject_id) REFERENCES meds_medication (id, subject_id) ON DELETE CASCADE NOT VALID",
    "ALTER TABLE meds_event VALIDATE CONSTRAINT meds_event_medication_same_subject",
    "ALTER TABLE meds_photo ADD CONSTRAINT meds_photo_medication_same_subject FOREIGN KEY (medication_id, "
    "subject_id) REFERENCES meds_medication (id, subject_id) ON DELETE CASCADE NOT VALID",
    "ALTER TABLE meds_photo VALIDATE CONSTRAINT meds_photo_medication_same_subject",
    "ALTER TABLE meds_lookup ADD CONSTRAINT meds_lookup_medication_same_subject FOREIGN KEY (medication_id, "
    "subject_id) REFERENCES meds_medication (id, subject_id) ON DELETE CASCADE NOT VALID",
    "ALTER TABLE meds_lookup VALIDATE CONSTRAINT meds_lookup_medication_same_subject",
]

BACKWARD = [
    "ALTER TABLE meds_lookup DROP CONSTRAINT IF EXISTS meds_lookup_medication_same_subject",
    "ALTER TABLE meds_photo DROP CONSTRAINT IF EXISTS meds_photo_medication_same_subject",
    "ALTER TABLE meds_event DROP CONSTRAINT IF EXISTS meds_event_medication_same_subject",
    "ALTER TABLE meds_medication DROP CONSTRAINT IF EXISTS meds_medication_id_subject",
]


class Migration(migrations.Migration):
    atomic = False

    dependencies = [("meds", "0006_one_answer_per_intake")]

    operations = [migrations.RunSQL(FORWARD, BACKWARD)]
