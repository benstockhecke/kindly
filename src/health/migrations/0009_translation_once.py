"""
DA-02 (data architecture review 2026-12-08, ADR-0112): every row a mapper
writes carries its position, unique per raw record, so a second copy of the
same translation fails in the database. Old rows keep an empty position and
are replaced at their next translation.

The unique indexes are built CONCURRENTLY (no lock that stops writes on the
largest tables), so this migration is not atomic.
"""

from django.db import migrations, models

TABLES = {"observation": "observation_once", "episode": "episode_once"}


def _state(model, name):
    return migrations.AddConstraint(
        model_name=model,
        constraint=models.UniqueConstraint(
            fields=["raw_record", "ordinal"], condition=models.Q(ordinal__isnull=False), name=name
        ),
    )


class Migration(migrations.Migration):
    atomic = False

    dependencies = [
        ("health", "0008_database_defaults"),
        ("sources", "0014_database_defaults"),
    ]

    operations = [
        migrations.AddField(
            model_name="episode", name="ordinal", field=models.SmallIntegerField(blank=True, null=True)
        ),
        migrations.AddField(
            model_name="observation", name="ordinal", field=models.SmallIntegerField(blank=True, null=True)
        ),
    ] + [
        migrations.SeparateDatabaseAndState(
            state_operations=[_state(table, name)],
            database_operations=[
                migrations.RunSQL(
                    f"CREATE UNIQUE INDEX CONCURRENTLY IF NOT EXISTS {name} ON {table} (raw_record_id, ordinal) "
                    "WHERE ordinal IS NOT NULL",
                    f"DROP INDEX CONCURRENTLY IF EXISTS {name}",
                )
            ],
        )
        for table, name in TABLES.items()
    ]
