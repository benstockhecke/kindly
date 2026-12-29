import django.db.models.expressions
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("assistant", "0012_effort")]

    operations = [
        migrations.AddField(
            model_name="assistantsettings",
            name="calendars",
            field=models.JSONField(
                blank=True, db_default=django.db.models.expressions.Value({}, models.JSONField()), default=dict
            ),
        ),
    ]
