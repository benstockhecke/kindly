"""ADR-0145: the predefined roles of an existing installation get the rights for groups of people and for seeing the
medical functions once (new installations get them when the roles are created)."""

from django.db import migrations

RIGHTS = {
    "Volle Verwaltung": [("accounts", "persongroup", c) for c in ("view", "add", "change", "delete")]
    + [("core", "medicalpart", "view")],
    "Prüfung": [("accounts", "persongroup", "view"), ("core", "medicalpart", "view")],
}
NAMES = {"persongroup": "group of people", "medicalpart": "medical part"}


def give(apps, schema_editor):
    db = schema_editor.connection.alias
    Group = apps.get_model("auth", "Group")
    if not Group.objects.using(db).filter(name__in=RIGHTS).exists():
        return
    ContentType = apps.get_model("contenttypes", "ContentType")
    Permission = apps.get_model("auth", "Permission")
    AdminRole = apps.get_model("accounts", "AdminRole")
    for name, codes in RIGHTS.items():
        group = Group.objects.using(db).filter(name=name).first()
        if group is None or not AdminRole.objects.using(db).filter(group=group, predefined=True).exists():
            continue
        for app, model, action in codes:
            ct, _ = ContentType.objects.using(db).get_or_create(app_label=app, model=model)
            perm, _ = Permission.objects.using(db).get_or_create(
                content_type=ct, codename=f"{action}_{model}", defaults={"name": f"Can {action} {NAMES[model]}"}
            )
            group.permissions.add(perm)


class Migration(migrations.Migration):
    dependencies = [
        ("modules", "0003_request_actions"),
        ("accounts", "0029_person_group"),
        ("core", "0013_medical_part"),
    ]

    operations = [migrations.RunPython(give, migrations.RunPython.noop)]
