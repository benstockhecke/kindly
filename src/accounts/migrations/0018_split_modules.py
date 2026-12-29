"""Building blocks that covered two subjects were split (request, 2026-12-05:
whoever had one keeps both halves."""

from django.db import migrations

SPLIT = {
    "sleep": ["cpap"],
    "visit": ["emergency"],
    "pregnancy": ["postpartum"],
    "stress": ["mindfulness"],
    "cycle": ["fertility"],
}


def keep_both(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    for user in User.objects.exclude(modules=[]):
        modules = list(user.modules or [])
        added = [new for old, news in SPLIT.items() if old in modules for new in news if new not in modules]
        if added:
            user.modules = modules + added
            user.save(update_fields=["modules"])


class Migration(migrations.Migration):
    dependencies = [("accounts", "0017_modules")]

    operations = [migrations.RunPython(keep_both, migrations.RunPython.noop)]
