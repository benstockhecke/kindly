"""ADR-0150: predefined roles get a key and from now on belong to the release (accounts.roles.ensure_predefined_roles
brings them in line after every migrate).

So that no account gets more or fewer rights through this update, a predefined role that has members becomes a role
of one's own, "<name> (bisher)", with exactly its rights and members; the predefined one is created anew. Roles
without members just get their key. This runs after the last migrations that gave rights to the predefined roles,
so the role keeps what the release before would have given it.
"""

from django.db import migrations, models

KEYS = {
    "Volle Verwaltung": "admin",
    "Support": "support",
    "Sicherheit": "security",
    "Prüfung": "audit",
    "Bausteine": "offer",
}
NOTE = (
    "Rechte wie vor dem Rollenkonzept v2 (ADR-0150), unverändert übernommen. Ersetze sie durch eine "
    "vordefinierte Rolle und lösche sie dann."
)


def keep_rights(apps, schema_editor):
    db = schema_editor.connection.alias
    AdminRole = apps.get_model("accounts", "AdminRole")
    Group = apps.get_model("auth", "Group")
    User = apps.get_model("accounts", "User")
    used = set()
    for role in AdminRole.objects.using(db).select_related("group").filter(predefined=True).order_by("group__name"):
        group = role.group
        key = KEYS.get(group.name)
        taken = key in used or AdminRole.objects.using(db).filter(key=key).exclude(pk=role.pk).exists()
        if User.objects.using(db).filter(groups=group).exists() or key is None or taken:
            name, n = f"{group.name} (bisher)", 2
            while Group.objects.using(db).filter(name=name).exists():
                name, n = f"{group.name} (bisher {n})", n + 1
            group.name = name
            group.save(update_fields=["name"])
            role.predefined, role.key, role.description = False, None, NOTE
            role.save(update_fields=["predefined", "key", "description"])
        else:
            used.add(key)
            role.key = key
            role.save(update_fields=["key"])


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0032_notification_settings"),
        ("modules", "0004_rights_groups_medical"),
        ("notices", "0002_rights"),
    ]

    operations = [
        migrations.AddField(
            model_name="adminrole",
            name="key",
            field=models.CharField(blank=True, editable=False, max_length=40, null=True, unique=True),
        ),
        migrations.RunPython(keep_rights, migrations.RunPython.noop),
    ]
