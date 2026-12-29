from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("modules", "0002_rights_for_existing_roles")]

    operations = [
        migrations.AlterField(
            model_name="blockrequest",
            name="action",
            field=models.CharField(
                choices=[
                    ("install", "install"),
                    ("activate", "activate"),
                    ("deactivate", "deactivate"),
                    ("withdraw", "withdraw"),
                    ("uninstall", "delete"),
                    ("update", "update"),
                    ("uninstall_with_blocks", "delete with its own building blocks"),
                    ("approval_off", "no longer ask for approval"),
                ],
                max_length=30,
            ),
        ),
    ]
