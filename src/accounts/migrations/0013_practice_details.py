from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0012_official_name_body"),
    ]

    operations = [
        migrations.AddField(
            model_name="user",
            name="practice_phone",
            field=models.CharField(blank=True, default="", max_length=40, verbose_name="phone (practice)"),
        ),
        migrations.AddField(
            model_name="user",
            name="practice_email",
            field=models.EmailField(blank=True, default="", max_length=254, verbose_name="email address for patients"),
        ),
        migrations.AddField(
            model_name="user",
            name="practice_address",
            field=models.CharField(blank=True, default="", max_length=200, verbose_name="address of the practice"),
        ),
        migrations.AddField(
            model_name="user",
            name="listed",
            field=models.BooleanField(default=True, verbose_name="can be found in kindly"),
        ),
    ]
