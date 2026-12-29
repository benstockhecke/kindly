from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("analysis", "0005_trendlist"),
    ]

    operations = [
        migrations.AddField(
            model_name="trendlist",
            name="striking_size",
            field=models.FloatField(default=0.5),
        ),
    ]
