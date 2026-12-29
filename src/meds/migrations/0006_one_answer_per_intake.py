"""
DA-03 (data architecture review 2026-12-08, ADR-0112): one answer (taken or
skipped) per planned intake. Duplicates from double clicks are removed first,
the latest answer wins. The owner may only see rows in a subject's context
(FORCE), so the cleanup lifts FORCE for its own statement, inside this
migration's transaction.
"""

from django.db import migrations, models

CLEANUP = """
ALTER TABLE meds_event NO FORCE ROW LEVEL SECURITY;
DELETE FROM meds_event e USING meds_event f
 WHERE e.medication_id = f.medication_id AND e.day = f.day AND e.slot = f.slot AND e.slot <> ''
   AND e.kind IN ('taken', 'skipped') AND f.kind IN ('taken', 'skipped')
   AND (e.at, e.id) < (f.at, f.id);
ALTER TABLE meds_event FORCE ROW LEVEL SECURITY;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("meds", "0005_database_defaults"),
    ]

    operations = [
        migrations.RunSQL(CLEANUP, migrations.RunSQL.noop),
        migrations.AddConstraint(
            model_name="medicationevent",
            constraint=models.UniqueConstraint(
                condition=models.Q(("kind__in", ["taken", "skipped"]), models.Q(("slot", ""), _negated=True)),
                fields=("medication", "day", "slot"),
                name="meds_event_once",
            ),
        ),
    ]
