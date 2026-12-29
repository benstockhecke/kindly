"""The address book (ADR-0043): only the person's own rows."""

import django.db.models.deletion
from django.db import migrations, models

FORWARD = [
    "ALTER TABLE contacts_contact ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE contacts_contact FORCE ROW LEVEL SECURITY",
    """CREATE POLICY subject_isolation ON contacts_contact
        USING (subject_id = kindly_current_subject_id())
        WITH CHECK (subject_id = kindly_current_subject_id())""",
]
BACKWARD = [
    "DROP POLICY IF EXISTS subject_isolation ON contacts_contact",
    "ALTER TABLE contacts_contact NO FORCE ROW LEVEL SECURITY",
    "ALTER TABLE contacts_contact DISABLE ROW LEVEL SECURITY",
]


class Migration(migrations.Migration):
    initial = True
    dependencies = [("core", "0003_pwned")]

    operations = [
        migrations.CreateModel(
            name="Contact",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                (
                    "role",
                    models.CharField(
                        default="other",
                        max_length=20,
                        choices=[
                            ("psychotherapy", "Psychotherapy"),
                            ("psychiatry", "Psychiatry"),
                            ("gp", "General practice"),
                            ("specialist", "Specialist doctor"),
                            ("clinic", "Clinic"),
                            ("lab", "Laboratory"),
                            ("pharmacy", "Pharmacy"),
                            ("therapy", "Other therapy (physio, occupational ...)"),
                            ("crisis", "Crisis service"),
                            ("private", "Private person"),
                            ("other", "Other"),
                        ],
                    ),
                ),
                ("name", models.CharField(max_length=120)),
                ("organisation", models.CharField(blank=True, default="", max_length=120)),
                ("phone", models.CharField(blank=True, default="", max_length=40)),
                ("email", models.EmailField(blank=True, default="", max_length=254)),
                ("address", models.CharField(blank=True, default="", max_length=200)),
                ("note", models.CharField(blank=True, default="", max_length=500)),
                ("in_crisis_plan", models.BooleanField(default=False)),
                ("linked", models.UUIDField(blank=True, null=True)),
                ("seen", models.JSONField(default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "subject",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={"db_table": "contacts_contact", "ordering": ["name"]},
        ),
        migrations.RunSQL(FORWARD, BACKWARD),
    ]
