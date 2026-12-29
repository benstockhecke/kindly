"""
request, 2026-12-17: kindly's calendar entries carry a prefix ("kindly:") and kindly keeps their iCal UIDs. Every
calendar kindly writes into is due once, so the worker writes its entries again with the prefix and asks for the
iCal UIDs of the events it wrote before (planner.mirror).
"""

from django.db import migrations

FORWARD = [
    "ALTER TABLE source_connection NO FORCE ROW LEVEL SECURITY",
    """UPDATE source_connection SET options = coalesce(options, '{}'::jsonb) || '{"due": true}'::jsonb
        WHERE source IN ('gcal_write', 'outlook_write') AND status = 'active'""",
    "SET CONSTRAINTS ALL IMMEDIATE",
    "ALTER TABLE source_connection FORCE ROW LEVEL SECURITY",
]


class Migration(migrations.Migration):
    dependencies = [("sources", "0024_service_keys")]
    operations = [migrations.RunSQL(FORWARD, migrations.RunSQL.noop)]
