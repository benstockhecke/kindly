from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("assistant", "0011_morning_analysis")]

    operations = [
        migrations.AddField(
            model_name="assistantsettings",
            name="effort",
            field=models.CharField(blank=True, db_default="", default="", max_length=10),
        ),
    ]
