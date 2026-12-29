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
        ("documents", "0004_indexes"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AlterField(
                    model_name="document",
                    name="title",
                    field=core.sealed.SealedTextField(blank=True, default=str, max_length=200),
                ),
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        'ALTER TABLE documents_document ALTER COLUMN "title" DROP DEFAULT',
                        'ALTER TABLE documents_document ALTER COLUMN "title" TYPE jsonb USING to_jsonb("title")',
                    ],
                    'ALTER TABLE documents_document ALTER COLUMN "title" TYPE varchar(500) USING ("title" #>> \'{}\')',
                )
            ],
        ),
    ]
