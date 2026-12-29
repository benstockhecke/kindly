"""ADR-0047: simple or detailed view, and the area "women's health" on demand.
Existing accounts keep everything they know (detailed); new ones start simple."""

from django.db import migrations, models


def keep_detailed(apps, schema_editor):
    apps.get_model("accounts", "User").objects.update(view_mode="full")


class Migration(migrations.Migration):
    dependencies = [("accounts", "0014_directory_opt_in")]

    operations = [
        migrations.AddField(
            model_name="user",
            name="view_mode",
            field=models.CharField(
                choices=[("simple", "simple"), ("full", "detailed")],
                default="simple",
                max_length=10,
                verbose_name="view",
            ),
        ),
        migrations.AddField(
            model_name="user",
            name="womens_health",
            field=models.BooleanField(default=False, verbose_name="women's health"),
        ),
        migrations.RunPython(keep_detailed, migrations.RunPython.noop),
    ]
