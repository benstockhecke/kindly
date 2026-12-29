"""The worker finds documents waiting to be read (ADR-0044); reading and
writing them happens in the person's context like every other job."""

from django.db import migrations

FORWARD = [
    """CREATE POLICY worker_pending ON documents_document FOR SELECT TO kindly_worker
       USING (extraction->>'status' = 'pending')""",
]
BACKWARD = ["DROP POLICY IF EXISTS worker_pending ON documents_document"]


class Migration(migrations.Migration):
    dependencies = [("documents", "0001_initial")]
    operations = [migrations.RunSQL(FORWARD, BACKWARD)]
