"""
The assistant process finds the people who described a shared calendar (request, 2026-12-18, ADR-0191), to assess
which of its appointments concern them (planner.Involvement). Like worker_calendar_write (0019): read only, no
credentials; the assessment itself runs in the person's context.
"""

from django.db import migrations

FORWARD = """CREATE POLICY worker_shared_calendars ON source_connection FOR SELECT TO kindly_worker
    USING (source = 'outlook_write' AND status = 'active'
           AND coalesce(options->'write'->>'shared_note', '') <> '')"""
BACKWARD = "DROP POLICY IF EXISTS worker_shared_calendars ON source_connection"


class Migration(migrations.Migration):
    dependencies = [("sources", "0025_calendar_write_again")]
    operations = [migrations.RunSQL(FORWARD, BACKWARD)]
