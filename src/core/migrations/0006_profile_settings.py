"""
DA-16 / DA-19 (data architecture review 2026-12-08, ADR-0113): the person's
profile settings under the pseudonym, starting with the time zone. Only the
person's own row (RLS).
"""

import django.db.models.deletion
from django.db import migrations, models

FORWARD = [
    "ALTER TABLE profile_settings ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE profile_settings FORCE ROW LEVEL SECURITY",
    """CREATE POLICY subject_isolation ON profile_settings
       USING (subject_id = kindly_current_subject_id())
       WITH CHECK (subject_id = kindly_current_subject_id())""",
]
BACKWARD = [
    "DROP POLICY IF EXISTS subject_isolation ON profile_settings",
    "ALTER TABLE profile_settings NO FORCE ROW LEVEL SECURITY",
    "ALTER TABLE profile_settings DISABLE ROW LEVEL SECURITY",
]


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0005_export_file"),
    ]

    operations = [
        migrations.CreateModel(
            name="ProfileSettings",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("time_zone", models.CharField(db_default="Europe/Berlin", default="Europe/Berlin", max_length=64)),
                (
                    "subject",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={"db_table": "profile_settings"},
        ),
        migrations.RunSQL(FORWARD, BACKWARD),
    ]
