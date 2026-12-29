"""Building blocks and themes given to groups only, for a trial (ADR-0146)."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0013_medical_part")]

    operations = [
        migrations.CreateModel(
            name="BlockAudience",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("kind", models.CharField(choices=[("module", "building block"), ("theme", "theme")], max_length=10)),
                ("key", models.CharField(max_length=40)),
                ("groups", models.JSONField(blank=True, default=list)),
                ("changed_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "db_table": "block_audience",
                "constraints": [models.UniqueConstraint(fields=("kind", "key"), name="block_audience_once")],
            },
        ),
    ]
