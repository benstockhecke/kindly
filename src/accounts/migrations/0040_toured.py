from django.db import migrations, models


def seen(apps, schema_editor):
    """Accounts that exist already know their way: the introduction is for new ones (ADR-0193)."""
    apps.get_model("accounts", "User").objects.update(toured=True)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0039_trusted_devices")]

    operations = [
        migrations.AddField(
            model_name="user",
            name="toured",
            field=models.BooleanField(default=False, db_default=False),
        ),
        migrations.RunPython(seen, migrations.RunPython.noop),
    ]
