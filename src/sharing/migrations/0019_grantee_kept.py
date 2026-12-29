"""
DB-07, DA-20 (data architecture review 2026-12-08, ADR-0114): when the
recipient deletes their account, the share stays as the sharing person's
record of their consent: the key sets ``grantee`` to NULL, and this trigger
ends the share and forgets the address hash, so nobody who later signs up
with the same address can claim it. Runs in the same row as the referential
action (as the table owner, so the guard trigger lets it through).
"""

import django.db.models.deletion
from django.db import migrations, models

FUNCTION = """CREATE OR REPLACE FUNCTION kindly_share_grantee_gone() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      IF OLD.grantee_id IS NOT NULL AND NEW.grantee_id IS NULL THEN
        NEW.revoked_at := coalesce(OLD.revoked_at, now());
        NEW.grantee_hmac := '';
      END IF;
      RETURN NEW;
    END $$"""


class Migration(migrations.Migration):
    dependencies = [("sharing", "0018_checks")]

    operations = [
        migrations.AlterField(
            model_name="share",
            name="grantee",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.DB_SET_NULL,
                related_name="+",
                to="core.subject",
            ),
        ),
        migrations.RunSQL(
            [
                FUNCTION,
                """CREATE TRIGGER share_grantee_gone BEFORE UPDATE OF grantee_id ON share
                          FOR EACH ROW EXECUTE FUNCTION kindly_share_grantee_gone()""",
            ],
            [
                "DROP TRIGGER IF EXISTS share_grantee_gone ON share",
                "DROP FUNCTION IF EXISTS kindly_share_grantee_gone()",
            ],
        ),
    ]
