"""The week plan (ADR-0045): only the person's own rows."""

import uuid

import django.db.models.deletion
from django.db import migrations, models

FORWARD = [
    "ALTER TABLE planner_entry ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE planner_entry FORCE ROW LEVEL SECURITY",
    """CREATE POLICY subject_isolation ON planner_entry
        USING (subject_id = kindly_current_subject_id())
        WITH CHECK (subject_id = kindly_current_subject_id())""",
]
BACKWARD = [
    "DROP POLICY IF EXISTS subject_isolation ON planner_entry",
    "ALTER TABLE planner_entry NO FORCE ROW LEVEL SECURITY",
    "ALTER TABLE planner_entry DISABLE ROW LEVEL SECURITY",
]


class Migration(migrations.Migration):
    initial = True
    dependencies = [("core", "0003_pwned")]

    operations = [
        migrations.CreateModel(
            name="PlanEntry",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("uid", models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
                (
                    "kind",
                    models.CharField(
                        default="other",
                        max_length=20,
                        choices=[
                            ("appointment", "Appointment"),
                            ("activity", "Activity"),
                            ("routine", "Routine"),
                            ("rest", "Rest"),
                            ("other", "Other"),
                        ],
                    ),
                ),
                ("box", models.JSONField()),
                ("day", models.DateField()),
                ("start", models.TimeField(blank=True, null=True)),
                ("end", models.TimeField(blank=True, null=True)),
                ("weekly", models.BooleanField(default=False)),
                (
                    "origin",
                    models.CharField(
                        default="self",
                        max_length=20,
                        choices=[("self", "myself"), ("professional", "therapist"), ("assistant", "assistant")],
                    ),
                ),
                ("suggested_by", models.UUIDField(blank=True, null=True)),
                (
                    "status",
                    models.CharField(
                        default="planned",
                        max_length=20,
                        choices=[
                            ("planned", "planned"),
                            ("suggested", "suggested"),
                            ("declined", "declined"),
                            ("done", "done"),
                            ("skipped", "did not happen"),
                        ],
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "subject",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={"db_table": "planner_entry", "ordering": ["day", "start"]},
        ),
        migrations.RunSQL(FORWARD, BACKWARD),
    ]
