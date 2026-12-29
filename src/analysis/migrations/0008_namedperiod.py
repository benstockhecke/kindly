"""Named periods (ADR-0028), with the same Row-Level Security as all health data."""

import django.db.models.deletion
from django.db import migrations, models

FORWARD = [
    "ALTER TABLE analysis_named_period ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE analysis_named_period FORCE ROW LEVEL SECURITY",
    """CREATE POLICY subject_isolation ON analysis_named_period
        USING (subject_id = kindly_current_subject_id())
        WITH CHECK (subject_id = kindly_current_subject_id())""",
]
BACKWARD = [
    "DROP POLICY IF EXISTS subject_isolation ON analysis_named_period",
    "ALTER TABLE analysis_named_period NO FORCE ROW LEVEL SECURITY",
    "ALTER TABLE analysis_named_period DISABLE ROW LEVEL SECURITY",
]


class Migration(migrations.Migration):
    dependencies = [
        ("analysis", "0007_analysisschedule"),
        ("core", "0003_pwned"),
    ]

    operations = [
        migrations.CreateModel(
            name="NamedPeriod",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=60)),
                ("start", models.DateField()),
                ("end", models.DateField()),
                (
                    "subject",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={"db_table": "analysis_named_period", "ordering": ["-start", "id"]},
        ),
        migrations.RunSQL(FORWARD, BACKWARD),
    ]
