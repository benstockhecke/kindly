"""ADR-0146: the predefined roles of an existing installation get the rights for announcements and the maintenance
mode once (new installations get them when the roles are created)."""

from django.db import migrations

ALL = [
    ("view", "Can view announcement"),
    ("add", "Can add announcement"),
    ("change", "Can change announcement"),
    ("delete", "Can delete announcement"),
]
RIGHTS = {
    "Volle Verwaltung": [(f"{a}_announcement", n) for a, n in ALL]
    + [("switch_maintenance", "Switch the maintenance mode on and off")],
    "Prüfung": [("view_announcement", "Can view announcement")],
}


def give(apps, schema_editor):
    db = schema_editor.connection.alias
    Group = apps.get_model("auth", "Group")
    if not Group.objects.using(db).filter(name__in=RIGHTS).exists():
        return
    ContentType = apps.get_model("contenttypes", "ContentType")
    Permission = apps.get_model("auth", "Permission")
    AdminRole = apps.get_model("accounts", "AdminRole")
    ct, _ = ContentType.objects.using(db).get_or_create(app_label="notices", model="announcement")
    for name, codes in RIGHTS.items():
        group = Group.objects.using(db).filter(name=name).first()
        if group is None or not AdminRole.objects.using(db).filter(group=group, predefined=True).exists():
            continue
        for codename, label in codes:
            perm, _ = Permission.objects.using(db).get_or_create(
                content_type=ct, codename=codename, defaults={"name": label}
            )
            group.permissions.add(perm)


class Migration(migrations.Migration):
    dependencies = [("notices", "0001_initial")]

    operations = [migrations.RunPython(give, migrations.RunPython.noop)]
