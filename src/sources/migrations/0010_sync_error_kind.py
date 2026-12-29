"""What kind of error the last fetch had and a short technical note
(ADR-0029), so the page can say what the person can do about it."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("sources", "0009_schedule"),
    ]

    operations = [
        migrations.AddField(
            model_name="syncstate",
            name="last_error_kind",
            field=models.CharField(blank=True, default="", max_length=20),
        ),
        migrations.AddField(
            model_name="syncstate",
            name="last_error_detail",
            field=models.CharField(blank=True, default="", max_length=100),
        ),
    ]
