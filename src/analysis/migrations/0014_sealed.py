"""
DA-14 (data architecture review 2026-12-08, ADR-0116): free text that may name
a person or say something about health is encrypted (core.sealed). The column
becomes JSON; what is there stays readable as a JSON string until the worker
job core.seal encrypts it, person by person (queued by core 0009).
"""

import core.sealed
from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("analysis", "0013_indexes"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AlterField(
                    model_name="board",
                    name="name",
                    field=core.sealed.SealedTextField(blank=True, default=str, max_length=60),
                ),
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        'ALTER TABLE analysis_board ALTER COLUMN "name" DROP DEFAULT',
                        'ALTER TABLE analysis_board ALTER COLUMN "name" TYPE jsonb USING to_jsonb("name")',
                    ],
                    'ALTER TABLE analysis_board ALTER COLUMN "name" TYPE varchar(500) USING ("name" #>> \'{}\')',
                )
            ],
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AlterField(
                    model_name="namedperiod",
                    name="name",
                    field=core.sealed.SealedTextField(blank=True, default=str, max_length=60),
                ),
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        'ALTER TABLE analysis_named_period ALTER COLUMN "name" DROP DEFAULT',
                        'ALTER TABLE analysis_named_period ALTER COLUMN "name" TYPE jsonb USING to_jsonb("name")',
                    ],
                    'ALTER TABLE analysis_named_period ALTER COLUMN "name" TYPE varchar(500) USING ("name" #>> \'{}\')',
                )
            ],
        ),
    ]
