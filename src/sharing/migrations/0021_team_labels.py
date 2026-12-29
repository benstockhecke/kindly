"""
DA-14 / KON-03 (data architecture review 2026-12-08, ADR-0116): sharing with
a practice team wrote the colleague's name or email address into the label
("Coach · Dr. Example") in the data database. The name is shown from the
accounts database now; here it is taken out of existing labels. Reads the
accounts database (the migrate container reaches both) and only removes a
suffix that is exactly the name the label was built with. FORCE is lifted
for this migration's own statements.
"""

from django.db import migrations


def _shown(professional: bool, first_name: str, official_name: str, email: str) -> str:
    """The name the label was built with then (sharing.views.shown_name, copied: DA-28)."""
    if professional:
        return (first_name or "").strip() or email
    return (official_name or "").strip() or email


def clean(apps, schema_editor):
    from django.db import connections

    if schema_editor.connection.alias != "data":
        return
    with connections["default"].cursor() as cursor:
        cursor.execute(
            "SELECT subject_id, account_type, first_name, official_name, email FROM accounts_user "
            "WHERE subject_id IS NOT NULL"
        )
        names = {
            str(sid): _shown(kind == "professional", first, official, email)
            for sid, kind, first, official, email in cursor.fetchall()
        }
    with schema_editor.connection.cursor() as cursor:
        cursor.execute("ALTER TABLE share NO FORCE ROW LEVEL SECURITY")
        cursor.execute(
            "SELECT id, grantee_id, label FROM share WHERE grantee_id IS NOT NULL AND label LIKE %s", ["% · %"]
        )
        for pk, grantee, label in cursor.fetchall():
            name = names.get(str(grantee))
            if name and label.endswith(f" · {name}"):
                cursor.execute("UPDATE share SET label = %s WHERE id = %s", [label[: -len(f" · {name}")], pk])
        cursor.execute("ALTER TABLE share FORCE ROW LEVEL SECURITY")


class Migration(migrations.Migration):
    dependencies = [("sharing", "0020_shared_concepts_once")]
    operations = [migrations.RunPython(clean, migrations.RunPython.noop)]
