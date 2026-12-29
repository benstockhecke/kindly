"""ADR-0106: hints about early warning signs start switched off."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("mind", "0002_early_hints"),
    ]

    operations = [
        migrations.AlterField(
            model_name="mindsettings",
            name="early_hints",
            field=models.BooleanField(db_default=False, default=False),
        ),
    ]
