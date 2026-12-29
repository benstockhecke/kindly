"""The administration's catalogue (ADR-0143). Everything shipped until 2026-12-09 was offered: it is taken over as
installed and active (a server switch such as KINDLY_GLUCOSE still holds it back as before). Building blocks and
themes of later releases arrive as "not installed" and are installed in the administration."""

from django.db import migrations, models

MODULES = [
    "diary",
    "skills",
    "activities",
    "crisis",
    "early",
    "questionnaires",
    "stress",
    "mindfulness",
    "pain",
    "headache",
    "energy",
    "glucose",
    "cycle",
    "fertility",
    "pregnancy",
    "postpartum",
    "menopause",
    "bloodpressure",
    "men",
    "sexuality",
    "checkups",
    "meds",
    "plan",
    "lab",
    "visit",
    "emergency",
    "sleep",
    "cpap",
    "sleepcare",
    "training",
    "nutrition",
    "habits",
    "goals",
    "analysis",
    "focus",
    "shifts",
    "alcohol",
    "smokefree",
    "recovery",
]
THEMES = [
    "start",
    "depression",
    "tension",
    "stress",
    "bloodpressure",
    "glucose",
    "weight",
    "underweight",
    "eating",
    "headache",
    "shiftwork",
    "energy",
    "pain",
    "sleepcare",
    "sleep",
    "women",
    "menopause",
    "men",
    "checkups",
    "chronic",
    "support",
    "fitness",
    "adhd",
    "alcohol",
    "smokefree",
    "recovery",
    "insight",
]


def take_over(apps, schema_editor):
    BlockState = apps.get_model("core", "BlockState")
    BlockState.objects.using(schema_editor.connection.alias).bulk_create(
        [BlockState(kind="module", key=k) for k in MODULES] + [BlockState(kind="theme", key=k) for k in THEMES],
        ignore_conflicts=True,
    )


class Migration(migrations.Migration):
    dependencies = [("core", "0011_usage_count")]

    operations = [
        migrations.CreateModel(
            name="BlockState",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("kind", models.CharField(choices=[("module", "building block"), ("theme", "theme")], max_length=10)),
                ("key", models.CharField(max_length=40)),
                (
                    "state",
                    models.CharField(
                        choices=[("active", "active"), ("withdrawn", "withdrawn"), ("inactive", "inactive")],
                        default="active",
                        max_length=10,
                    ),
                ),
                ("version", models.PositiveIntegerField(default=1)),
                ("installed_at", models.DateTimeField(auto_now_add=True)),
                ("changed_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "db_table": "block_state",
                "constraints": [
                    models.UniqueConstraint(fields=("kind", "key"), name="block_state_once"),
                    models.CheckConstraint(condition=models.Q(kind__in=["module", "theme"]), name="block_state_kind"),
                    models.CheckConstraint(
                        condition=models.Q(state__in=["active", "withdrawn", "inactive"]), name="block_state_state"
                    ),
                ],
            },
        ),
        migrations.RunPython(take_over, migrations.RunPython.noop),
    ]
