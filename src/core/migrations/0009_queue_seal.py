"""
DA-14 (data architecture review 2026-12-08, ADR-0116): one job core.seal per
person, so the worker encrypts free text stored in plain text before (the
owner may list the pseudonyms, policy owner_list; the job table has no RLS).
"""

from django.db import migrations


def queue(apps, schema_editor):
    if schema_editor.connection.alias != "data":
        return
    with schema_editor.connection.cursor() as cursor:
        cursor.execute("""INSERT INTO worker_job (kind, ref, subject_id, priority, due_at, status, attempts, last_error,
                                                  created_at)
                          SELECT 'core.seal', id::text, id, 10, now(), 'queued', 0, '', now() FROM subject
                          ON CONFLICT (kind, ref) DO NOTHING""")


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0008_suggestion_orphaned"),
        ("documents", "0005_sealed"),
        ("contacts", "0003_sealed"),
        ("analysis", "0014_sealed"),
        ("sharing", "0022_sealed"),
    ]
    operations = [migrations.RunPython(queue, migrations.RunPython.noop)]
