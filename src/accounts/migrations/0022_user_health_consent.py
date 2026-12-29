"""ADR-0103: consent to processing health data. Existing accounts start
without it and are asked at their next visit."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0021_user_welcomed_alter_invitelink_account_type"),
    ]

    operations = [
        migrations.AddField(
            model_name="user",
            name="health_consent_version",
            field=models.CharField(blank=True, db_default="", default="", max_length=20),
        ),
        migrations.AddField(
            model_name="user",
            name="health_consent_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
