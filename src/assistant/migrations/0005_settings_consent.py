"""ADR-0103: the assistant asks for consent before anything is sent to the
provider, and no longer speaks up by itself unless the person turns it on.
Existing settings keep their choice of areas, but are asked for consent."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("assistant", "0004_knowledge_registry"),
    ]

    operations = [
        migrations.AlterField(
            model_name="assistantsettings",
            name="proactive",
            field=models.BooleanField(db_default=False, default=False),
        ),
        migrations.AddField(
            model_name="assistantsettings",
            name="consent_version",
            field=models.CharField(blank=True, db_default="", default="", max_length=20),
        ),
        migrations.AddField(
            model_name="assistantsettings",
            name="consent_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
