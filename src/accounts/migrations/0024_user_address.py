"""Decision 5.2 of the design review (ADR-0111): the form of address, du or Sie. With a default in the database,
so going back to an older release still works (DB-15)."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0023_database_defaults"),
    ]

    operations = [
        migrations.AddField(
            model_name="user",
            name="address",
            field=models.CharField(
                choices=[
                    ("du", "informal, for example: “Would you like …?” (du)"),
                    ("sie", "formal, for example: “Would you like …?” (Sie)"),
                ],
                db_default="du",
                default="du",
                max_length=3,
                verbose_name="form of address",
            ),
        ),
        migrations.AddField(
            model_name="user",
            name="address_asked",
            field=models.BooleanField(db_default=False, default=False),
        ),
    ]
