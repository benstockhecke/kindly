"""The kind of an account is fixed (ADR-0142): person, professional or administration account, chosen when it is
made, never changed. Until now an administration account was a flag (is_staff) on top of the kind, and the
administration could switch it; from here on it is a kind of its own, and the database refuses any change.

An account that is a professional account and has the flag as well cannot be told apart safely: the migration
stops and names how many there are; nothing is changed (the rehearsal against production's backup shows it).
"""

from django.db import migrations, models
from django.db.models import Q

FIXED = """
CREATE OR REPLACE FUNCTION accounts_user_kind_fixed() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.account_type IS DISTINCT FROM OLD.account_type OR NEW.is_staff IS DISTINCT FROM OLD.is_staff THEN
        RAISE EXCEPTION 'the kind of an account never changes (ADR-0142)' USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER accounts_user_kind_fixed BEFORE UPDATE OF account_type, is_staff ON accounts_user
    FOR EACH ROW EXECUTE FUNCTION accounts_user_kind_fixed();

CREATE OR REPLACE FUNCTION accounts_roles_for_admins() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM accounts_user WHERE id = NEW.user_id AND account_type = 'admin') THEN
        RAISE EXCEPTION 'roles of the administration are only for administration accounts (ADR-0142)'
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER accounts_roles_for_admins BEFORE INSERT OR UPDATE ON accounts_user_groups
    FOR EACH ROW EXECUTE FUNCTION accounts_roles_for_admins();
CREATE TRIGGER accounts_rights_for_admins BEFORE INSERT OR UPDATE ON accounts_user_user_permissions
    FOR EACH ROW EXECUTE FUNCTION accounts_roles_for_admins();

CREATE OR REPLACE FUNCTION accounts_practice_for_professionals() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM accounts_user WHERE id = NEW.user_id AND account_type = 'professional') THEN
        RAISE EXCEPTION 'practices are only for professional accounts (ADR-0142)' USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER accounts_practice_for_professionals BEFORE INSERT OR UPDATE ON accounts_practice_member
    FOR EACH ROW EXECUTE FUNCTION accounts_practice_for_professionals();
"""

UNFIXED = """
DROP TRIGGER IF EXISTS accounts_practice_for_professionals ON accounts_practice_member;
DROP FUNCTION IF EXISTS accounts_practice_for_professionals();
DROP TRIGGER IF EXISTS accounts_rights_for_admins ON accounts_user_user_permissions;
DROP TRIGGER IF EXISTS accounts_roles_for_admins ON accounts_user_groups;
DROP FUNCTION IF EXISTS accounts_roles_for_admins();
DROP TRIGGER IF EXISTS accounts_user_kind_fixed ON accounts_user;
DROP FUNCTION IF EXISTS accounts_user_kind_fixed();
"""


def admins_become_a_kind(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    flagged = Q(is_staff=True) | Q(is_superuser=True)
    mixed = User.objects.filter(flagged, account_type="professional").count()
    if mixed:
        raise RuntimeError(
            f"{mixed} professional account(s) are administration accounts as well; decide per account "
            "which kind it is before this migration (ADR-0142)"
        )
    User.objects.filter(flagged).update(account_type="admin", is_staff=True)
    # Roles only for administration accounts, practices only for professionals: the code never made anything
    # else (the old "make user account" cleared the roles). Should there be any, nothing is deleted silently.
    stray = (
        User.groups.through.objects.exclude(user__account_type="admin").count()
        + User.user_permissions.through.objects.exclude(user__account_type="admin").count()
        + apps.get_model("accounts", "PracticeMember").objects.exclude(user__account_type="professional").count()
    )
    if stray:
        raise RuntimeError(
            f"{stray} role(s), right(s) or practice membership(s) belong to an account of another "
            "kind; decide about them before this migration (ADR-0142)"
        )


def admins_back_to_a_flag(apps, schema_editor):
    apps.get_model("accounts", "User").objects.filter(account_type="admin").update(account_type="person")


class Migration(migrations.Migration):
    dependencies = [("accounts", "0027_recovery")]

    operations = [
        migrations.RunPython(admins_become_a_kind, admins_back_to_a_flag),
        migrations.AlterField(
            model_name="user",
            name="account_type",
            field=models.CharField(
                choices=[
                    ("person", "personal account"),
                    ("professional", "professional account"),
                    ("admin", "administration account"),
                ],
                db_default="person",
                default="person",
                editable=False,
                max_length=20,
                verbose_name="kind of account",
            ),
        ),
        migrations.AddConstraint(
            model_name="user",
            constraint=models.CheckConstraint(
                condition=Q(account_type="admin", is_staff=True) | (~Q(account_type="admin") & Q(is_staff=False)),
                name="user_staff_is_admin_kind",
            ),
        ),
        migrations.AddConstraint(
            model_name="user",
            constraint=models.CheckConstraint(
                condition=Q(is_superuser=False) | Q(account_type="admin"), name="user_superuser_is_admin_kind"
            ),
        ),
        migrations.RunSQL(FIXED, UNFIXED),
    ]
