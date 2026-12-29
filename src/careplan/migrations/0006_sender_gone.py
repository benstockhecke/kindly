"""
DB-07, DA-20 (data architecture review 2026-12-08, ADR-0114): the sender of a
suggestion is a pseudonym with a foreign key now. When the sender deletes their
account it becomes NULL, and an open suggestion ends (core 0008). Added NOT
VALID and then validated (D1 found no dangling sender on kindly-dev).
"""

from django.db import migrations

FORWARD = [
    """ALTER TABLE careplan_task ADD CONSTRAINT careplan_task_sender FOREIGN KEY (suggested_by)
       REFERENCES subject (id) ON DELETE SET NULL NOT VALID""",
    "ALTER TABLE careplan_task VALIDATE CONSTRAINT careplan_task_sender",
    """CREATE TRIGGER careplan_task_sender_gone BEFORE UPDATE OF suggested_by ON careplan_task
       FOR EACH ROW EXECUTE FUNCTION kindly_suggestion_orphaned()""",
]
BACKWARD = [
    "DROP TRIGGER IF EXISTS careplan_task_sender_gone ON careplan_task",
    "ALTER TABLE careplan_task DROP CONSTRAINT IF EXISTS careplan_task_sender",
]


class Migration(migrations.Migration):
    atomic = False

    dependencies = [("careplan", "0005_checks"), ("core", "0008_suggestion_orphaned")]

    operations = [migrations.RunSQL(FORWARD, BACKWARD)]
