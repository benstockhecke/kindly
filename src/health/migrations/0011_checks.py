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
        ("health", "0010_same_subject"),
        ("sources", "0016_checks"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddConstraint(
                    model_name="concept",
                    constraint=models.CheckConstraint(
                        condition=models.Q(
                            ("plausible_min__isnull", True),
                            ("plausible_max__isnull", True),
                            ("plausible_min__lte", models.F("plausible_max")),
                            _connector="OR",
                        ),
                        name="concept_plausible",
                    ),
                )
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        "ALTER TABLE concept ADD CONSTRAINT concept_plausible CHECK (plausible_min IS NULL OR plausible_max IS NULL OR plausible_min <= plausible_max) NOT VALID",
                        "ALTER TABLE concept VALIDATE CONSTRAINT concept_plausible",
                    ],
                    "ALTER TABLE concept DROP CONSTRAINT IF EXISTS concept_plausible",
                )
            ],
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddConstraint(
                    model_name="episode",
                    constraint=models.CheckConstraint(
                        condition=models.Q(
                            ("start__isnull", True),
                            ("end__isnull", True),
                            ("start__lte", models.F("end")),
                            _connector="OR",
                        ),
                        name="episode_order",
                    ),
                )
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        'ALTER TABLE episode ADD CONSTRAINT episode_order CHECK (start IS NULL OR "end" IS NULL OR start <= "end") NOT VALID',
                        "ALTER TABLE episode VALIDATE CONSTRAINT episode_order",
                    ],
                    "ALTER TABLE episode DROP CONSTRAINT IF EXISTS episode_order",
                )
            ],
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddConstraint(
                    model_name="episodelink",
                    constraint=models.CheckConstraint(
                        condition=models.Q(("first__lt", models.F("second"))), name="episode_link_order"
                    ),
                )
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        "ALTER TABLE episode_link ADD CONSTRAINT episode_link_order CHECK (first_id < second_id) NOT VALID",
                        "ALTER TABLE episode_link VALIDATE CONSTRAINT episode_link_order",
                    ],
                    "ALTER TABLE episode_link DROP CONSTRAINT IF EXISTS episode_link_order",
                )
            ],
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddConstraint(
                    model_name="episodelink",
                    constraint=models.CheckConstraint(
                        condition=models.Q(("decision__in", ["rejected", "joined"])), name="episode_link_decision"
                    ),
                )
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        "ALTER TABLE episode_link ADD CONSTRAINT episode_link_decision CHECK (decision IN ('rejected', 'joined')) NOT VALID",
                        "ALTER TABLE episode_link VALIDATE CONSTRAINT episode_link_decision",
                    ],
                    "ALTER TABLE episode_link DROP CONSTRAINT IF EXISTS episode_link_decision",
                )
            ],
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddConstraint(
                    model_name="observation",
                    constraint=models.CheckConstraint(
                        condition=models.Q(
                            ("start__isnull", True),
                            ("end__isnull", True),
                            ("start__lte", models.F("end")),
                            _connector="OR",
                        ),
                        name="observation_order",
                    ),
                )
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        'ALTER TABLE observation ADD CONSTRAINT observation_order CHECK (start IS NULL OR "end" IS NULL OR start <= "end") NOT VALID',
                        "ALTER TABLE observation VALIDATE CONSTRAINT observation_order",
                    ],
                    "ALTER TABLE observation DROP CONSTRAINT IF EXISTS observation_order",
                )
            ],
        ),
    ]
