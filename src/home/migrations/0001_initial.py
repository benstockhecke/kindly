"""The start page layout (ADR-0024), with the same Row-Level Security as all
health data."""

import django.db.models.deletion
from django.db import migrations, models

FORWARD = [
    "ALTER TABLE home_layout ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE home_layout FORCE ROW LEVEL SECURITY",
    """CREATE POLICY subject_isolation ON home_layout
        USING (subject_id = kindly_current_subject_id())
        WITH CHECK (subject_id = kindly_current_subject_id())""",
]
BACKWARD = [
    "DROP POLICY IF EXISTS subject_isolation ON home_layout",
    "ALTER TABLE home_layout NO FORCE ROW LEVEL SECURITY",
    "ALTER TABLE home_layout DISABLE ROW LEVEL SECURITY",
]


class Migration(migrations.Migration):
    initial = True
    dependencies = [("core", "0003_pwned")]

    operations = [
        migrations.CreateModel(
            name="HomeLayout",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("widgets", models.JSONField(default=list)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "subject",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={"db_table": "home_layout"},
        ),
        migrations.RunSQL(FORWARD, BACKWARD),
    ]
