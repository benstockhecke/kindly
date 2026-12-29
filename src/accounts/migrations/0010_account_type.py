"""Personal and professional accounts (ADR-0033)."""

from django.db import migrations, models

PROFESSIONS = [
    ("doctor", "Doctor"),
    ("psychotherapist", "Psychotherapist"),
    ("physiotherapist", "Physiotherapist"),
    ("nutrition", "Nutrition counsellor"),
    ("trainer", "Trainer or coach"),
    ("care", "Nursing or care"),
    ("other", "Other health profession"),
]


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0009_profilepicture"),
    ]

    operations = [
        migrations.AddField(
            model_name="user",
            name="account_type",
            field=models.CharField(
                choices=[("person", "personal account"), ("professional", "professional account")],
                default="person",
                max_length=20,
                verbose_name="kind of account",
            ),
        ),
        migrations.AddField(
            model_name="user",
            name="profession",
            field=models.CharField(
                blank=True, choices=PROFESSIONS, default="", max_length=30, verbose_name="profession"
            ),
        ),
        migrations.AddField(
            model_name="user",
            name="organisation",
            field=models.CharField(blank=True, default="", max_length=120, verbose_name="practice or institution"),
        ),
    ]
