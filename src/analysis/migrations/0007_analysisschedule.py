"""When the daily analyses run (ADR-0027). Row-Level Security as for all
health data; the worker may read the times of all persons to find due ones
(only pseudonym and times, like ``worker_schedule`` on sync_state)."""

import django.db.models.deletion
from django.db import migrations, models

FORWARD = [
    "ALTER TABLE analysis_schedule ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE analysis_schedule FORCE ROW LEVEL SECURITY",
    """CREATE POLICY subject_isolation ON analysis_schedule
        USING (subject_id = kindly_current_subject_id())
        WITH CHECK (subject_id = kindly_current_subject_id())""",
    """CREATE POLICY worker_schedule ON analysis_schedule FOR SELECT TO kindly_worker
        USING (true)""",
]
BACKWARD = [
    "DROP POLICY IF EXISTS worker_schedule ON analysis_schedule",
    "DROP POLICY IF EXISTS subject_isolation ON analysis_schedule",
    "ALTER TABLE analysis_schedule NO FORCE ROW LEVEL SECURITY",
    "ALTER TABLE analysis_schedule DISABLE ROW LEVEL SECURITY",
]


class Migration(migrations.Migration):
    dependencies = [
        ("analysis", "0006_trendlist_striking_size"),
        ("core", "0003_pwned"),
    ]

    operations = [
        migrations.CreateModel(
            name="AnalysisSchedule",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("due_at", models.DateTimeField()),
                ("last_run_at", models.DateTimeField(blank=True, null=True)),
                (
                    "subject",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={
                "db_table": "analysis_schedule",
                "indexes": [models.Index(fields=["due_at"], name="analysis_schedule_due")],
            },
        ),
        migrations.RunSQL(FORWARD, BACKWARD),
    ]
