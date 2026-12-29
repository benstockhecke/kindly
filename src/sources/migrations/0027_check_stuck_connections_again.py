"""
Connections that stopped with "needs attention" are checked once more (request, 2026-12-18: "der fddb Abruf ist noch
immer gestört"). From 2026-12-08 to 2026-12-16 the network layer lost every cookie (core/net.py), so signing in to
fddb and other sources with a session failed; that stopped their fetches until the person pressed "check again",
and the stop outlived the fix. "Being verified" lets the worker try each once: a refused password stops again.
The owner sees every row only with the isolation switched off for this one statement, in this transaction.
"""

from django.db import migrations

FORWARD = [
    "ALTER TABLE source_connection NO FORCE ROW LEVEL SECURITY",
    "UPDATE source_connection SET status = 'pending', status_detail = '' WHERE status = 'needs_attention'",
    "ALTER TABLE source_connection FORCE ROW LEVEL SECURITY",
]


class Migration(migrations.Migration):
    dependencies = [("sources", "0026_worker_shared_calendars")]
    operations = [migrations.RunSQL(FORWARD, migrations.RunSQL.noop)]
