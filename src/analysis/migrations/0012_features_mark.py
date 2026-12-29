"""DA-11 (data architecture review 2026-12-08, ADR-0115): the stored features are rebuilt only when the data
changed; this column remembers from what they were computed."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("analysis", "0011_checks"),
    ]

    operations = [
        migrations.AddField(
            model_name="analysisschedule",
            name="features_mark",
            field=models.CharField(blank=True, db_default="", default="", max_length=64),
        ),
    ]
