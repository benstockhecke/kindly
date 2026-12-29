"""A topic's own suggestion for the week (Zielgruppen Z1): the origin "topic". The CHECK is replaced NOT VALID
and then validated, as in 0003 (no exclusive lock for a scan)."""

from django.db import migrations, models


class Migration(migrations.Migration):
    atomic = False

    dependencies = [("planner", "0004_sender_gone")]

    operations = [
        migrations.AlterField(
            model_name="planentry",
            name="origin",
            field=models.CharField(
                choices=[
                    ("self", "myself"),
                    ("professional", "therapist"),
                    ("assistant", "assistant"),
                    ("topic", "%(brand)s, from your topic"),
                ],
                default="self",
                max_length=20,
            ),
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.RemoveConstraint(model_name="planentry", name="planner_entry_origin"),
                migrations.AddConstraint(
                    model_name="planentry",
                    constraint=models.CheckConstraint(
                        condition=models.Q(("origin__in", ["self", "professional", "assistant", "topic"])),
                        name="planner_entry_origin",
                    ),
                ),
            ],
            database_operations=[
                migrations.RunSQL(
                    [
                        "ALTER TABLE planner_entry DROP CONSTRAINT IF EXISTS planner_entry_origin",
                        "ALTER TABLE planner_entry ADD CONSTRAINT planner_entry_origin "
                        "CHECK (origin IN ('self', 'professional', 'assistant', 'topic')) NOT VALID",
                        "ALTER TABLE planner_entry VALIDATE CONSTRAINT planner_entry_origin",
                    ],
                    [
                        "ALTER TABLE planner_entry DROP CONSTRAINT IF EXISTS planner_entry_origin",
                        "ALTER TABLE planner_entry ADD CONSTRAINT planner_entry_origin "
                        "CHECK (origin IN ('self', 'professional', 'assistant'))",
                    ],
                )
            ],
        ),
    ]
