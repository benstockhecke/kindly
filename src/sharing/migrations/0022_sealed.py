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
        ("sharing", "0021_team_labels"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AlterField(
                    model_name="share",
                    name="label",
                    field=core.sealed.SealedTextField(blank=True, default=str, max_length=100, verbose_name="for whom"),
                ),
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        'ALTER TABLE share ALTER COLUMN "label" DROP DEFAULT',
                        'ALTER TABLE share ALTER COLUMN "label" TYPE jsonb USING to_jsonb("label")',
                    ],
                    'ALTER TABLE share ALTER COLUMN "label" TYPE varchar(500) USING ("label" #>> \'{}\')',
                )
            ],
        ),
    ]
