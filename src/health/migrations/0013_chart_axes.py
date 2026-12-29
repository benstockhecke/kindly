"""The value axes of the charts as the person set them (ADR-0120), with the same
Row-Level Security as all health data."""

import django.db.models.deletion
from django.db import migrations, models

FORWARD = [
    "ALTER TABLE health_chart_axes ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE health_chart_axes FORCE ROW LEVEL SECURITY",
    """CREATE POLICY subject_isolation ON health_chart_axes
        USING (subject_id = kindly_current_subject_id())
        WITH CHECK (subject_id = kindly_current_subject_id())""",
]
BACKWARD = [
    "DROP POLICY IF EXISTS subject_isolation ON health_chart_axes",
    "ALTER TABLE health_chart_axes NO FORCE ROW LEVEL SECURITY",
    "ALTER TABLE health_chart_axes DISABLE ROW LEVEL SECURITY",
]


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0010_profile_fields"),
        ("health", "0012_indexes"),
    ]

    operations = [
        migrations.CreateModel(
            name="ChartAxes",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("axes", models.JSONField(default=dict)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "subject",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={"db_table": "health_chart_axes"},
        ),
        migrations.RunSQL(FORWARD, BACKWARD),
    ]
