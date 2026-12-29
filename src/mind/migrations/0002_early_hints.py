from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("mind", "0001_settings")]

    operations = [
        migrations.AddField(model_name="mindsettings", name="early_hints", field=models.BooleanField(default=True))
    ]
