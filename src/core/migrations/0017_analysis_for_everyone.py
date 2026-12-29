"""ADR-0169: the analyses are on for every person, once also for the accounts that chose their modules before
(request, 2026-12-12: the link "Auswertungen" led them to the self-experiments). Whoever switches them off later keeps
them off. Each row is changed in that person's own Row-Level Security context, like 0010_profile_fields."""

from django.db import migrations


def switch_on(apps, schema_editor):
    from django.db import connections

    if schema_editor.connection.alias != "data":
        return
    with connections["default"].cursor() as cursor:
        cursor.execute("SELECT subject_id FROM accounts_user WHERE subject_id IS NOT NULL AND modules_chosen")
        subjects = [row[0] for row in cursor.fetchall()]
    with schema_editor.connection.cursor() as cursor:
        for subject_id in subjects:
            cursor.execute("SELECT set_config('kindly.subject_id', %s, true)", [str(subject_id)])
            cursor.execute(
                """UPDATE profile_settings SET modules = modules || '["analysis"]'::jsonb
                   WHERE subject_id = %s AND NOT modules ? 'analysis'""",
                [subject_id],
            )
        cursor.execute("SELECT set_config('kindly.subject_id', '', true)")


class Migration(migrations.Migration):
    dependencies = [("core", "0016_illness_block")]

    operations = [migrations.RunPython(switch_on, migrations.RunPython.noop)]
