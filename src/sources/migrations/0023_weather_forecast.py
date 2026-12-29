"""ADR-0173: the weather source also fetches the forecast for the weather widget. Connections made before get the new
data type at once instead of only after their next check; each row in the person's own Row-Level Security context,
like core/0017_analysis_for_everyone."""

from django.db import migrations


def add_forecast(apps, schema_editor):
    from django.db import connections

    if schema_editor.connection.alias != "data":
        return
    with connections["default"].cursor() as cursor:
        cursor.execute("SELECT subject_id FROM accounts_user WHERE subject_id IS NOT NULL")
        subjects = [row[0] for row in cursor.fetchall()]
    with schema_editor.connection.cursor() as cursor:
        for subject_id in subjects:
            cursor.execute("SELECT set_config('kindly.subject_id', %s, true)", [str(subject_id)])
            cursor.execute(
                """INSERT INTO sync_state (subject_id, connection_id, data_type, strategy, next_run_at, failures,
                                           last_error, last_error_kind, last_error_detail)
                   SELECT subject_id, id, 'forecast', 'full_list', now(), 0, '', '', ''
                   FROM source_connection WHERE subject_id = %s AND source = 'weather'
                   ON CONFLICT (connection_id, data_type) DO NOTHING""",
                [subject_id],
            )
        cursor.execute("SELECT set_config('kindly.subject_id', '', true)")


class Migration(migrations.Migration):
    dependencies = [("sources", "0022_upload_pieces_same_subject")]

    operations = [migrations.RunPython(add_forecast, migrations.RunPython.noop)]
