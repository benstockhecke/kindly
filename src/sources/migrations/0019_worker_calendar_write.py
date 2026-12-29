"""
The worker finds the calendars it has to write into (ADR-0140) across subjects: only connections for writing,
active, and with something to do. Like worker_pending (0002): read only, no credentials, no health data; the
writing itself runs in the person's context.
"""

from django.db import migrations

FORWARD = """CREATE POLICY worker_calendar_write ON source_connection FOR SELECT TO kindly_worker
    USING (source IN ('gcal_write', 'outlook_write') AND status = 'active'
           AND (options->>'due' = 'true' OR NOT (options ? 'written_at')))"""
BACKWARD = "DROP POLICY IF EXISTS worker_calendar_write ON source_connection"


class Migration(migrations.Migration):
    dependencies = [("sources", "0018_device")]
    operations = [migrations.RunSQL(FORWARD, BACKWARD)]
