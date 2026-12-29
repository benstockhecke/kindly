"""ADR-0143: the predefined roles of an existing installation get the rights of the catalogue once (new
installations get them when the roles are created). Roles an admin changed by hand keep what they have, plus these
rights only for "Volle Verwaltung" (everything) and "Prüfung" (see)."""

from django.db import migrations

RIGHTS = {
    "Volle Verwaltung": ["view_cataloguepolicy", "switch_block", "install_block", "approve_block"],
    "Prüfung": ["view_cataloguepolicy"],
}
OLD = "Everything in the administration except roles, account types and deleting accounts (those need all permissions)."
NEW = "Everything in the administration except roles and deleting accounts (those need all permissions)."
LABELS = {
    "view_cataloguepolicy": "Can view catalogue settings",
    "switch_block": "Activate, deactivate and withdraw building blocks and themes",
    "install_block": "Install and delete building blocks and themes",
    "approve_block": "Approve or reject changes of building blocks and themes asked for by others",
}


def give(apps, schema_editor):
    db = schema_editor.connection.alias
    Group = apps.get_model("auth", "Group")
    if not Group.objects.using(db).filter(name__in=RIGHTS).exists():
        return  # a new installation: the roles come with all their rights later
    ContentType = apps.get_model("contenttypes", "ContentType")
    Permission = apps.get_model("auth", "Permission")
    AdminRole = apps.get_model("accounts", "AdminRole")
    ct, _ = ContentType.objects.using(db).get_or_create(app_label="modules", model="cataloguepolicy")
    perms = {
        code: Permission.objects.using(db).get_or_create(
            content_type=ct, codename=code, defaults={"name": LABELS[code]}
        )[0]
        for code in LABELS
    }
    for name, codes in RIGHTS.items():
        group = Group.objects.using(db).filter(name=name).first()
        if group is not None and AdminRole.objects.using(db).filter(group=group, predefined=True).exists():
            group.permissions.add(*[perms[c] for c in codes])
    AdminRole.objects.using(db).filter(group__name="Volle Verwaltung", description=OLD).update(description=NEW)


class Migration(migrations.Migration):
    dependencies = [
        ("modules", "0001_initial"),
        ("accounts", "0028_fixed_account_kind"),
        ("contenttypes", "0002_remove_content_type_name"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [migrations.RunPython(give, migrations.RunPython.noop)]
