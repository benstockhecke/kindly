"""ADR-0149: notification settings of an account (messages, reminders by email)."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("accounts", "0031_audit_event")]

    operations = [
        migrations.AddField(
            model_name="user",
            name="message_mail",
            field=models.CharField(
                choices=[("now", "at once"), ("daily", "once a day, in the evening"), ("off", "never")],
                db_default="now",
                default="now",
                max_length=8,
                verbose_name="new messages by email",
            ),
        ),
        migrations.AddField(
            model_name="user",
            name="reminder_mail",
            field=models.BooleanField(db_default=True, default=True, verbose_name="reminders by email"),
        ),
        migrations.AddField(
            model_name="user", name="message_mail_pending", field=models.DateTimeField(blank=True, null=True)
        ),
        migrations.AddField(
            model_name="user", name="message_mail_last", field=models.DateTimeField(blank=True, null=True)
        ),
    ]
