"""The package "carer" is now "support" (getting support); recommendations
already made keep pointing to it. Row-level security is forced on the table,
so the owner lifts it for this one statement."""

from django.db import migrations

FORWARD = [
    "ALTER TABLE careplan_task NO FORCE ROW LEVEL SECURITY",
    "UPDATE careplan_task SET spec = jsonb_set(spec, '{package}', '\"support\"') "
    "WHERE kind = 'package' AND spec->>'package' = 'carer'",
    "ALTER TABLE careplan_task FORCE ROW LEVEL SECURITY",
]
BACKWARD = [
    "ALTER TABLE careplan_task NO FORCE ROW LEVEL SECURITY",
    "UPDATE careplan_task SET spec = jsonb_set(spec, '{package}', '\"carer\"') "
    "WHERE kind = 'package' AND spec->>'package' = 'support'",
    "ALTER TABLE careplan_task FORCE ROW LEVEL SECURITY",
]


class Migration(migrations.Migration):
    dependencies = [("careplan", "0003_package")]

    operations = [migrations.RunSQL(FORWARD, BACKWARD)]
