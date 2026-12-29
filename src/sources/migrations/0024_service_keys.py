"""ADR-0175: keys and settings of the services kindly uses, entered in the administration."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("sources", "0023_weather_forecast")]

    operations = [
        migrations.CreateModel(
            name="ServiceKey",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=50, unique=True)),
                ("value", models.CharField(blank=True, db_default="", default="", max_length=300)),
                ("key_id", models.CharField(blank=True, db_default="", default="", max_length=64)),
                ("ciphertext", models.BinaryField(blank=True, null=True)),
                ("hint", models.CharField(blank=True, db_default="", default="", max_length=8)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"db_table": "service_key", "verbose_name": "key of a service"},
        ),
    ]
