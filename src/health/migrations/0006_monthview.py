"""The chosen values of the month calendar (ADR-0028), with the same
Row-Level Security as all health data."""

import django.db.models.deletion
from django.db import migrations, models

FORWARD = [
    "ALTER TABLE health_month_view ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE health_month_view FORCE ROW LEVEL SECURITY",
    """CREATE POLICY subject_isolation ON health_month_view
        USING (subject_id = kindly_current_subject_id())
        WITH CHECK (subject_id = kindly_current_subject_id())""",
]
BACKWARD = [
    "DROP POLICY IF EXISTS subject_isolation ON health_month_view",
    "ALTER TABLE health_month_view NO FORCE ROW LEVEL SECURITY",
    "ALTER TABLE health_month_view DISABLE ROW LEVEL SECURITY",
]


class Migration(migrations.Migration):
    dependencies = [
        ("health", "0005_remove_diary_concepts"),
        ("core", "0003_pwned"),
    ]

    operations = [
        migrations.CreateModel(
            name="MonthView",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("codes", models.JSONField(default=list)),
                (
                    "subject",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={"db_table": "health_month_view"},
        ),
        migrations.RunSQL(FORWARD, BACKWARD),
    ]
