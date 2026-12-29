"""The order of the sources per area (ADR-0030), with the same Row-Level
Security as all health data."""

import django.db.models.deletion
from django.db import migrations, models

FORWARD = [
    "ALTER TABLE health_source_priority ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE health_source_priority FORCE ROW LEVEL SECURITY",
    """CREATE POLICY subject_isolation ON health_source_priority
        USING (subject_id = kindly_current_subject_id())
        WITH CHECK (subject_id = kindly_current_subject_id())""",
]
BACKWARD = [
    "DROP POLICY IF EXISTS subject_isolation ON health_source_priority",
    "ALTER TABLE health_source_priority NO FORCE ROW LEVEL SECURITY",
    "ALTER TABLE health_source_priority DISABLE ROW LEVEL SECURITY",
]


class Migration(migrations.Migration):
    dependencies = [
        ("health", "0006_monthview"),
        ("core", "0003_pwned"),
    ]

    operations = [
        migrations.CreateModel(
            name="SourcePriority",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("order", models.JSONField(default=dict)),
                (
                    "subject",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={"db_table": "health_source_priority"},
        ),
        migrations.RunSQL(FORWARD, BACKWARD),
    ]
