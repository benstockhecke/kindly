"""Groups of people (ADR-0145): personal and professional accounts, never administration accounts."""

from django.conf import settings
from django.db import migrations, models

NO_ADMINS = """
CREATE OR REPLACE FUNCTION accounts_group_no_admins() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM accounts_user WHERE id = NEW.user_id AND account_type = 'admin') THEN
        RAISE EXCEPTION 'administration accounts have roles, not groups (ADR-0145)' USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER accounts_group_no_admins BEFORE INSERT OR UPDATE ON accounts_person_group_members
    FOR EACH ROW EXECUTE FUNCTION accounts_group_no_admins();
"""
ADMINS_TOO = """
DROP TRIGGER IF EXISTS accounts_group_no_admins ON accounts_person_group_members;
DROP FUNCTION IF EXISTS accounts_group_no_admins();
"""


class Migration(migrations.Migration):
    dependencies = [("accounts", "0028_fixed_account_kind")]

    operations = [
        migrations.CreateModel(
            name="PersonGroup",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=80, unique=True, verbose_name="name")),
                ("description", models.CharField(blank=True, default="", max_length=300, verbose_name="description")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "members",
                    models.ManyToManyField(blank=True, related_name="person_groups", to=settings.AUTH_USER_MODEL),
                ),
            ],
            options={
                "db_table": "accounts_person_group",
                "ordering": ["name"],
                "verbose_name": "group of people",
                "verbose_name_plural": "groups of people",
            },
        ),
        migrations.RunSQL(NO_ADMINS, ADMINS_TOO),
    ]
