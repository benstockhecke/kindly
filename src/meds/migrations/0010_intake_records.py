"""
DA-13 (data architecture review 2026-12-08, ADR-0117): the answers and side
effects stored so far become raw records of the common model, as meds/intake.py
writes them from now on; the recomputation queued after the migration
translates them. Person by person, each in their own Row-Level Security
context (set for the transaction). The hash is copied from
sources.sync.payload_hash (migrations import no live code, DA-28).
"""

import hashlib
import json

from django.db import migrations


def _hash(payload: dict) -> str:
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()


def forward(apps, schema_editor):
    if schema_editor.connection.alias != "data":
        return
    with schema_editor.connection.cursor() as cursor:
        cursor.execute("SELECT id FROM subject")  # owner_list: the pseudonyms, nothing else
        subjects = [row[0] for row in cursor.fetchall()]
    for subject in subjects:
        _one(schema_editor, subject)


def _one(schema_editor, subject):
    with schema_editor.connection.cursor() as cursor:
        cursor.execute("SELECT set_config('kindly.subject_id', %s, true)", [str(subject)])
        cursor.execute("""SELECT e.id, e.subject_id, m.uid, e.kind, e.day, e.slot, e.strength, e.at
                            FROM meds_event e JOIN meds_medication m ON m.id = e.medication_id
                           WHERE (e.kind IN ('taken', 'skipped') AND e.slot <> '')
                              OR (e.kind = 'effect' AND e.strength IS NOT NULL)""")
        for pk, subject_id, uid, kind, day, slot, strength, at in cursor.fetchall():
            payload = {"medication": str(uid), "day": day.isoformat(), "slot": slot, "kind": kind}
            if kind == "effect":
                payload["strength"] = strength
            key = f"{uid}|{day.isoformat()}|{slot}" if slot else f"{uid}|{day.isoformat()}|effect-{pk}"
            cursor.execute(
                """INSERT INTO raw_record (subject_id, source, external_account_id, data_type, source_key,
                                                      payload, payload_sha256, occurred_at, occurred_tz, first_seen_at,
                                                      last_seen_at, missing_in_full_syncs)
                              VALUES (%s, 'kindly', 'self', 'med_intake', %s, %s, %s, %s, 'Europe/Berlin', %s, %s, 0)
                              ON CONFLICT DO NOTHING""",
                [subject_id, key, json.dumps(payload), _hash(payload), at, at, at],
            )
        cursor.execute("SELECT set_config('kindly.subject_id', '', true)")


class Migration(migrations.Migration):
    dependencies = [("meds", "0009_indexes"), ("sources", "0018_device")]
    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
