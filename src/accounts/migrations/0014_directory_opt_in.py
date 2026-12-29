"""ADR-0046: a professional is found in the directory only after choosing it
(opt-in). Nobody has chosen it yet, so nobody is listed."""

from django.db import migrations, models


def nobody_listed(apps, schema_editor):
    apps.get_model("accounts", "User").objects.update(listed=False)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0013_practice_details")]

    operations = [
        migrations.AlterField(
            model_name="user",
            name="listed",
            field=models.BooleanField(default=False, verbose_name="can be found in kindly"),
        ),
        migrations.RunPython(nobody_listed, migrations.RunPython.noop),
    ]
