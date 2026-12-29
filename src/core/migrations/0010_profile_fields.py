"""
DA-16 (data architecture review 2026-12-08, ADR-0116): packages, modules,
women's health, the equations for body fat and the year of birth under the
pseudonym. The values are copied from the accounts database (the migrate
container reaches both) and emptied there, so the accounts database no longer
says who uses the package "depression" or CPAP. Each row is written in that
person's own Row-Level Security context (set for the transaction).
"""

import json

from django.db import migrations, models


def move(apps, schema_editor):
    from django.db import connections

    if schema_editor.connection.alias != "data":
        return
    accounts = connections["default"]
    with accounts.cursor() as cursor:
        cursor.execute("""SELECT column_name FROM information_schema.columns
                          WHERE table_name = 'accounts_user' AND column_name = 'packages'""")
        if not cursor.fetchone():
            return  # a database without the old columns (created after the next release)
        cursor.execute("""SELECT subject_id, modules, packages, womens_health, body_formula, birth_year FROM accounts_user
                          WHERE subject_id IS NOT NULL""")
        rows = cursor.fetchall()
    with schema_editor.connection.cursor() as cursor:
        for subject_id, modules, packages, womens, formula, year in rows:
            cursor.execute("SELECT set_config('kindly.subject_id', %s, true)", [str(subject_id)])
            loaded = [v if not isinstance(v, str) else json.loads(v) for v in (modules, packages)]
            cursor.execute(
                "INSERT INTO subject (id, created_at) VALUES (%s, now()) ON CONFLICT (id) DO NOTHING", [subject_id]
            )
            cursor.execute(
                """INSERT INTO profile_settings (subject_id, modules, packages, womens_health, body_formula,
                                                            birth_year)
                              VALUES (%s, %s, %s, %s, %s, %s)
                              ON CONFLICT (subject_id) DO UPDATE SET modules = EXCLUDED.modules,
                                packages = EXCLUDED.packages, womens_health = EXCLUDED.womens_health,
                                body_formula = EXCLUDED.body_formula, birth_year = EXCLUDED.birth_year""",
                [
                    subject_id,
                    json.dumps(loaded[0] or []),
                    json.dumps(loaded[1] or []),
                    bool(womens),
                    formula or "",
                    year,
                ],
            )
        cursor.execute("SELECT set_config('kindly.subject_id', '', true)")
    with accounts.cursor() as cursor:
        cursor.execute("""UPDATE accounts_user SET modules = '[]', packages = '[]', womens_health = false,
                          body_formula = '', birth_year = NULL""")


class Migration(migrations.Migration):
    dependencies = [("core", "0009_queue_seal")]

    operations = [
        migrations.AddField(
            model_name="profilesettings",
            name="modules",
            field=models.JSONField(blank=True, db_default=models.Value([], models.JSONField()), default=list),
        ),
        migrations.AddField(
            model_name="profilesettings",
            name="packages",
            field=models.JSONField(blank=True, db_default=models.Value([], models.JSONField()), default=list),
        ),
        migrations.AddField(
            model_name="profilesettings",
            name="womens_health",
            field=models.BooleanField(db_default=False, default=False),
        ),
        migrations.AddField(
            model_name="profilesettings",
            name="body_formula",
            field=models.CharField(blank=True, db_default="", default="", max_length=10),
        ),
        migrations.AddField(
            model_name="profilesettings", name="birth_year", field=models.SmallIntegerField(blank=True, null=True)
        ),
        migrations.RunPython(move, migrations.RunPython.noop),
    ]
