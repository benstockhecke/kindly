"""The assistant process may see the planned entries the assistant made, of everyone, to keep its trainings in
line with the person's calendar (ADR-0191, assistant/follow.py). It changes them only as the person
(subject_isolation) and only their day, time and box (grants)."""

from django.db import migrations

POLICY = """CREATE POLICY worker_follow ON planner_entry FOR SELECT TO kindly_worker
            USING (origin = 'assistant' AND status = 'planned')"""


class Migration(migrations.Migration):
    dependencies = [
        ("planner", "0005_topic_origin"),
    ]

    operations = [
        migrations.RunSQL(POLICY, "DROP POLICY IF EXISTS worker_follow ON planner_entry"),
    ]
