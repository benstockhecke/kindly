"""ADR-0070: the packages a person switched on are stored; existing accounts
get every package whose building blocks are all on. Men's health was split
into prostate ("men") and sexuality: whoever had it keeps both."""

from django.db import migrations, models


def packages_from_modules(apps, schema_editor):
    from modules.registry import PACKAGES

    User = apps.get_model("accounts", "User")
    for user in User.objects.filter(modules_chosen=True):
        if "men" in (user.modules or []) and "sexuality" not in user.modules:
            user.modules = [*user.modules, "sexuality"]
            user.save(update_fields=["modules"])
        on = set(user.modules or [])
        user.packages = [p.key for p in PACKAGES.values() if set(p.modules) <= on]
        user.save(update_fields=["packages"])


class Migration(migrations.Migration):
    dependencies = [("accounts", "0018_split_modules")]

    operations = [
        migrations.AddField(
            model_name="user",
            name="packages",
            field=models.JSONField(blank=True, default=list, verbose_name="packages"),
        ),
        migrations.RunPython(packages_from_modules, migrations.RunPython.noop),
    ]
