"""
ADR-0153 (request, 2026-12-10: people do not see each other's data, as a rule of the database.

Once: shares to an account for people close to the person (partner, family, friend) and shares a personal account
took end now; links for people close to the person end a week after they were made at the latest. Then a check
constraint makes both impossible: a share for people close to the person is a link of at most seven days, a share
for a caring relative goes to an account. That a personal account never takes a share is in
sharing.context.claim_shares (the accounts live in the other database).

Reads the accounts database (the migrate container reaches both, as 0021). FORCE is lifted for this migration's own
statements; the roles are copied here (migrations import no live code, DA-28).
"""

from datetime import timedelta

from django.db import migrations, models

PRIVATE = ["partner", "family", "friend"]


def end(apps, schema_editor):
    from django.db import connections

    if schema_editor.connection.alias != "data":
        return
    with connections["default"].cursor() as cursor:
        cursor.execute("SELECT subject_id FROM accounts_user WHERE account_type = 'person' AND subject_id IS NOT NULL")
        people = [str(row[0]) for row in cursor.fetchall()]
    with schema_editor.connection.cursor() as cursor:
        cursor.execute("ALTER TABLE share NO FORCE ROW LEVEL SECURITY")
        statements(cursor, people)
        cursor.execute("ALTER TABLE share FORCE ROW LEVEL SECURITY")


def statements(cursor, people):
    cursor.execute(
        "UPDATE share SET revoked_at = now() WHERE revoked_at IS NULL AND kind = 'account' "
        "AND (role = ANY(%s) OR grantee_id::text = ANY(%s))",
        [PRIVATE, people],
    )
    cursor.execute(
        "UPDATE share SET valid_until = created_at + interval '7 days' WHERE kind = 'link' "
        "AND role = ANY(%s) AND valid_until > created_at + interval '7 days'",
        [PRIVATE],
    )
    cursor.execute(
        "UPDATE share SET revoked_at = now() WHERE revoked_at IS NULL AND role = 'relative' AND kind <> 'account'"
    )


class Migration(migrations.Migration):
    dependencies = [("sharing", "0026_relative_role")]

    operations = [
        migrations.RunPython(end, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name="share",
            constraint=models.CheckConstraint(
                condition=~models.Q(role__in=PRIVATE)
                | models.Q(revoked_at__isnull=False)
                | models.Q(kind="link", valid_until__lte=models.F("created_at") + timedelta(days=7)),
                name="share_private_short_link",
            ),
        ),
        migrations.AddConstraint(
            model_name="share",
            constraint=models.CheckConstraint(
                condition=~models.Q(role="relative") | models.Q(revoked_at__isnull=False) | models.Q(kind="account"),
                name="share_relative_account",
            ),
        ),
    ]
