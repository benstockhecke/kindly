"""ADR-0058: modules per person. Existing accounts keep everything they had
(all modules, women's health only if switched on); new ones start small."""

from django.db import migrations, models

ALL = [
    "diary",
    "skills",
    "activities",
    "crisis",
    "early",
    "questionnaires",
    "pain",
    "meds",
    "plan",
    "lab",
    "visit",
    "sleep",
    "training",
    "nutrition",
    "goals",
    "analysis",
]
WOMEN = ["cycle", "pregnancy", "menopause"]


def keep_everything(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    for user in User.objects.all():
        user.modules = ALL + (WOMEN if user.womens_health else [])
        user.modules_chosen = True
        user.save(update_fields=["modules", "modules_chosen"])


class Migration(migrations.Migration):
    dependencies = [("accounts", "0016_practices_proxy")]

    operations = [
        migrations.AddField(
            model_name="user", name="modules", field=models.JSONField(blank=True, default=list, verbose_name="modules")
        ),
        migrations.AddField(model_name="user", name="modules_chosen", field=models.BooleanField(default=False)),
        migrations.RunPython(keep_everything, migrations.RunPython.noop),
    ]
