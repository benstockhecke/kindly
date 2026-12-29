"""The morning analysis (ADR-0172): its settings, and the assistant process may see the settings of exactly the
people who switched it on, to start their analysis in the morning."""

from django.db import migrations, models

POLICY = """CREATE POLICY worker_morning ON assistant_settings FOR SELECT TO kindly_worker
            USING (morning @> '{"on": true}'::jsonb)"""


class Migration(migrations.Migration):
    dependencies = [
        ("assistant", "0010_user_instructions"),
    ]

    operations = [
        migrations.AddField(
            model_name="assistantsettings",
            name="morning",
            field=models.JSONField(blank=True, db_default=models.Value({}, models.JSONField()), default=dict),
        ),
        migrations.RunSQL(POLICY, "DROP POLICY IF EXISTS worker_morning ON assistant_settings"),
    ]
