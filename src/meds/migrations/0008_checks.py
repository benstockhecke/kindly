"""
DA-06 (data architecture review 2026-12-08, ADR-0114): business rules in the
database, not only in Python: orders (start before end), ranges and the
status values Row-Level Security policies rely on.

Each CHECK is added NOT VALID (no scan under an exclusive lock) and then
validated (a scan that lets reads and writes go on). Not atomic for that
reason: each statement commits on its own. The checks of schema.md C1 found
no violating row on kindly-dev.
"""

from django.db import migrations, models


class Migration(migrations.Migration):
    atomic = False

    dependencies = [
        ("core", "0007_checks"),
        ("meds", "0007_same_subject"),
    ]

    operations = [
        migrations.AlterField(
            model_name="medicationevent",
            name="kind",
            field=models.CharField(
                choices=[("taken", "taken"), ("skipped", "skipped"), ("effect", "effect")], max_length=10
            ),
        ),
        migrations.AlterField(
            model_name="medicationlookup",
            name="status",
            field=models.CharField(
                choices=[
                    ("pending", "pending"),
                    ("found", "found"),
                    ("none", "none"),
                    ("failed", "failed"),
                    ("unavailable", "unavailable"),
                ],
                default="pending",
                max_length=12,
            ),
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddConstraint(
                    model_name="medication",
                    constraint=models.CheckConstraint(
                        condition=models.Q(
                            ("start__isnull", True),
                            ("end__isnull", True),
                            ("start__lte", models.F("end")),
                            _connector="OR",
                        ),
                        name="meds_medication_order",
                    ),
                )
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        'ALTER TABLE meds_medication ADD CONSTRAINT meds_medication_order CHECK (start IS NULL OR "end" IS NULL OR start <= "end") NOT VALID',
                        "ALTER TABLE meds_medication VALIDATE CONSTRAINT meds_medication_order",
                    ],
                    "ALTER TABLE meds_medication DROP CONSTRAINT IF EXISTS meds_medication_order",
                )
            ],
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddConstraint(
                    model_name="medicationevent",
                    constraint=models.CheckConstraint(
                        condition=models.Q(("kind__in", ["taken", "skipped", "effect"])), name="meds_event_kind"
                    ),
                )
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        "ALTER TABLE meds_event ADD CONSTRAINT meds_event_kind CHECK (kind IN ('taken', 'skipped', 'effect')) NOT VALID",
                        "ALTER TABLE meds_event VALIDATE CONSTRAINT meds_event_kind",
                    ],
                    "ALTER TABLE meds_event DROP CONSTRAINT IF EXISTS meds_event_kind",
                )
            ],
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddConstraint(
                    model_name="medicationevent",
                    constraint=models.CheckConstraint(
                        condition=models.Q(("strength__isnull", True), ("strength__lte", 3), _connector="OR"),
                        name="meds_event_strength",
                    ),
                )
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        "ALTER TABLE meds_event ADD CONSTRAINT meds_event_strength CHECK (strength IS NULL OR strength <= 3) NOT VALID",
                        "ALTER TABLE meds_event VALIDATE CONSTRAINT meds_event_strength",
                    ],
                    "ALTER TABLE meds_event DROP CONSTRAINT IF EXISTS meds_event_strength",
                )
            ],
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddConstraint(
                    model_name="medicationlookup",
                    constraint=models.CheckConstraint(
                        condition=models.Q(("status__in", ["pending", "found", "none", "failed", "unavailable"])),
                        name="meds_lookup_status",
                    ),
                )
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        "ALTER TABLE meds_lookup ADD CONSTRAINT meds_lookup_status CHECK (status IN ('pending', 'found', 'none', 'failed', 'unavailable')) NOT VALID",
                        "ALTER TABLE meds_lookup VALIDATE CONSTRAINT meds_lookup_status",
                    ],
                    "ALTER TABLE meds_lookup DROP CONSTRAINT IF EXISTS meds_lookup_status",
                )
            ],
        ),
    ]
