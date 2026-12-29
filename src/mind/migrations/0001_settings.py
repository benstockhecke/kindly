"""The diary settings (ADR-0042), with the same Row-Level Security as all
health data: only the person's own row."""

import django.db.models.deletion
from django.db import migrations, models

FORWARD = [
    "ALTER TABLE mind_settings ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE mind_settings FORCE ROW LEVEL SECURITY",
    """CREATE POLICY subject_isolation ON mind_settings
        USING (subject_id = kindly_current_subject_id())
        WITH CHECK (subject_id = kindly_current_subject_id())""",
]
BACKWARD = [
    "DROP POLICY IF EXISTS subject_isolation ON mind_settings",
    "ALTER TABLE mind_settings NO FORCE ROW LEVEL SECURITY",
    "ALTER TABLE mind_settings DISABLE ROW LEVEL SECURITY",
]


class Migration(migrations.Migration):
    initial = True
    dependencies = [
        ("core", "0003_pwned"),
    ]

    operations = [
        migrations.CreateModel(
            name="MindSettings",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("topics", models.JSONField(default=list)),
                ("zones", models.JSONField(default=dict)),
                ("skills", models.JSONField(default=list)),
                ("crisis", models.JSONField(default=dict)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "subject",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={"db_table": "mind_settings"},
        ),
        migrations.RunSQL(FORWARD, BACKWARD),
    ]
