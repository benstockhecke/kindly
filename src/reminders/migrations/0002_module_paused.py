from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("reminders", "0001_initial")]

    operations = [
        migrations.AddField(model_name="reminder", name="module_paused", field=models.BooleanField(default=False))
    ]
