"""The audit log (ADR-0148); the predefined roles "Volle Verwaltung" and "Prüfung" of an existing installation get
the rights to read it and the operations log once."""

from django.db import migrations, models
from django.utils import timezone

ROLES = ("Volle Verwaltung", "Prüfung")
RIGHTS = [
    ("accounts", "auditevent", "view_auditevent", "Can view audit log entry"),
    ("core", "opsevent", "view_opsevent", "Can view ops event"),
]


def give(apps, schema_editor):
    db = schema_editor.connection.alias
    Group = apps.get_model("auth", "Group")
    AdminRole = apps.get_model("accounts", "AdminRole")
    if not Group.objects.using(db).filter(name__in=ROLES).exists():
        return
    ContentType = apps.get_model("contenttypes", "ContentType")
    Permission = apps.get_model("auth", "Permission")
    perms = []
    for app, model, codename, name in RIGHTS:
        ct, _ = ContentType.objects.using(db).get_or_create(app_label=app, model=model)
        perm, _ = Permission.objects.using(db).get_or_create(
            content_type=ct, codename=codename, defaults={"name": name}
        )
        perms.append(perm)
    for group in Group.objects.using(db).filter(name__in=ROLES):
        if AdminRole.objects.using(db).filter(group=group, predefined=True).exists():
            group.permissions.add(*perms)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0030_password_reset_right")]

    operations = [
        migrations.CreateModel(
            name="AuditEvent",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("at", models.DateTimeField(db_index=True, default=timezone.now)),
                ("actor_id", models.PositiveIntegerField(blank=True, null=True)),
                ("actor", models.CharField(blank=True, default="", max_length=254)),
                ("action", models.CharField(max_length=60)),
                ("target", models.CharField(blank=True, default="", max_length=120)),
                ("detail", models.CharField(blank=True, default="", max_length=300)),
                ("ip", models.GenericIPAddressField(blank=True, null=True)),
                ("previous", models.CharField(blank=True, default="", max_length=64)),
                ("digest", models.CharField(max_length=64)),
            ],
            options={
                "db_table": "audit_event",
                "verbose_name": "audit log entry",
                "verbose_name_plural": "audit log",
                "indexes": [models.Index(fields=["target", "-at"], name="audit_event_target")],
            },
        ),
        migrations.RunPython(give, migrations.RunPython.noop),
    ]
