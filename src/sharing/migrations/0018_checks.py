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
        ("sharing", "0017_same_subject"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddConstraint(
                    model_name="share",
                    constraint=models.CheckConstraint(
                        condition=models.Q(("kind__in", ["account", "link"])), name="share_kind"
                    ),
                )
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        "ALTER TABLE share ADD CONSTRAINT share_kind CHECK (kind IN ('account', 'link')) NOT VALID",
                        "ALTER TABLE share VALIDATE CONSTRAINT share_kind",
                    ],
                    "ALTER TABLE share DROP CONSTRAINT IF EXISTS share_kind",
                )
            ],
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddConstraint(
                    model_name="share",
                    constraint=models.CheckConstraint(
                        condition=models.Q(("kind", "account"), ("valid_until__isnull", False), _connector="OR"),
                        name="share_link_ends",
                    ),
                )
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        "ALTER TABLE share ADD CONSTRAINT share_link_ends CHECK (kind = 'account' OR valid_until IS NOT NULL) NOT VALID",
                        "ALTER TABLE share VALIDATE CONSTRAINT share_link_ends",
                    ],
                    "ALTER TABLE share DROP CONSTRAINT IF EXISTS share_link_ends",
                )
            ],
        ),
    ]
