"""
DA-05 (data architecture review 2026-12-08, ADR-0114): values, episodes and decisions point only at raw records and episodes of the same person.

Foreign key checks bypass Row-Level Security, so without this a row of one
person could point at a row of another. Built like core.isolation.subject_key
and same_subject (the SQL is copied here, migrations import no live code,
DA-28): the unique index CONCURRENTLY, the keys NOT VALID and then validated,
so no long lock. Not atomic for that reason.
"""

from django.db import migrations

FORWARD = [
    "CREATE UNIQUE INDEX CONCURRENTLY IF NOT EXISTS episode_id_subject ON episode (id, subject_id)",
    "ALTER TABLE episode ADD CONSTRAINT episode_id_subject UNIQUE USING INDEX episode_id_subject",
    "ALTER TABLE episode ADD CONSTRAINT episode_raw_record_same_subject FOREIGN KEY (raw_record_id, subject_id) "
    "REFERENCES raw_record (id, subject_id) ON DELETE CASCADE NOT VALID",
    "ALTER TABLE episode VALIDATE CONSTRAINT episode_raw_record_same_subject",
    "ALTER TABLE observation ADD CONSTRAINT observation_raw_record_same_subject FOREIGN KEY (raw_record_id, "
    "subject_id) REFERENCES raw_record (id, subject_id) ON DELETE CASCADE NOT VALID",
    "ALTER TABLE observation VALIDATE CONSTRAINT observation_raw_record_same_subject",
    "ALTER TABLE observation ADD CONSTRAINT observation_episode_same_subject FOREIGN KEY (episode_id, "
    "subject_id) REFERENCES episode (id, subject_id) ON DELETE CASCADE NOT VALID",
    "ALTER TABLE observation VALIDATE CONSTRAINT observation_episode_same_subject",
    "ALTER TABLE episode_link ADD CONSTRAINT episode_link_first_same_subject FOREIGN KEY (first_id, subject_id) "
    "REFERENCES raw_record (id, subject_id) ON DELETE CASCADE NOT VALID",
    "ALTER TABLE episode_link VALIDATE CONSTRAINT episode_link_first_same_subject",
    "ALTER TABLE episode_link ADD CONSTRAINT episode_link_second_same_subject FOREIGN KEY (second_id, "
    "subject_id) REFERENCES raw_record (id, subject_id) ON DELETE CASCADE NOT VALID",
    "ALTER TABLE episode_link VALIDATE CONSTRAINT episode_link_second_same_subject",
]

BACKWARD = [
    "ALTER TABLE episode_link DROP CONSTRAINT IF EXISTS episode_link_second_same_subject",
    "ALTER TABLE episode_link DROP CONSTRAINT IF EXISTS episode_link_first_same_subject",
    "ALTER TABLE observation DROP CONSTRAINT IF EXISTS observation_episode_same_subject",
    "ALTER TABLE observation DROP CONSTRAINT IF EXISTS observation_raw_record_same_subject",
    "ALTER TABLE episode DROP CONSTRAINT IF EXISTS episode_raw_record_same_subject",
    "ALTER TABLE episode DROP CONSTRAINT IF EXISTS episode_id_subject",
]


class Migration(migrations.Migration):
    atomic = False

    dependencies = [("health", "0009_translation_once"), ("sources", "0015_same_subject")]

    operations = [migrations.RunSQL(FORWARD, BACKWARD)]
