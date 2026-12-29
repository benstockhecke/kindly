"""The tabs of the analysis workspace (ADR-0021), with the same Row-Level
Security as all health data."""

import django.db.models.deletion
from django.db import migrations, models

FORWARD = [
    "ALTER TABLE analysis_board ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE analysis_board FORCE ROW LEVEL SECURITY",
    """CREATE POLICY subject_isolation ON analysis_board
        USING (subject_id = kindly_current_subject_id())
        WITH CHECK (subject_id = kindly_current_subject_id())""",
]
BACKWARD = [
    "DROP POLICY IF EXISTS subject_isolation ON analysis_board",
    "ALTER TABLE analysis_board NO FORCE ROW LEVEL SECURITY",
    "ALTER TABLE analysis_board DISABLE ROW LEVEL SECURITY",
]


class Migration(migrations.Migration):
    dependencies = [
        ("analysis", "0003_alter_analysisrun_requested_by"),
        ("core", "0003_pwned"),
    ]

    operations = [
        migrations.CreateModel(
            name="Board",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=60)),
                ("position", models.PositiveIntegerField(default=0)),
                ("config", models.JSONField(default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "subject",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={"db_table": "analysis_board", "ordering": ["position", "id"]},
        ),
        migrations.RunSQL(FORWARD, BACKWARD),
    ]
