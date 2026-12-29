import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0011_professional_review"),
    ]

    operations = [
        migrations.AddField(
            model_name="user",
            name="official_name",
            field=models.CharField(blank=True, default="", max_length=120, verbose_name="full name"),
        ),
        migrations.AddField(
            model_name="user",
            name="birth_year",
            field=models.PositiveSmallIntegerField(
                blank=True,
                null=True,
                verbose_name="year of birth",
                validators=[
                    django.core.validators.MinValueValidator(1900),
                    django.core.validators.MaxValueValidator(2100),
                ],
            ),
        ),
        migrations.AddField(
            model_name="user",
            name="body_formula",
            field=models.CharField(
                blank=True,
                choices=[("male", "for men"), ("female", "for women")],
                default="",
                max_length=10,
                verbose_name="equations for body fat",
            ),
        ),
    ]
