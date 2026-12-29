"""
DA-05 (data architecture review 2026-12-08, ADR-0114): a document names only a contact of the same person.

Foreign key checks bypass Row-Level Security, so without this a row of one
person could point at a row of another. Built like core.isolation.subject_key
and same_subject (the SQL is copied here, migrations import no live code,
DA-28): the unique index CONCURRENTLY, the keys NOT VALID and then validated,
so no long lock. Not atomic for that reason.
"""

from django.db import migrations

FORWARD = [
    "CREATE UNIQUE INDEX CONCURRENTLY IF NOT EXISTS contacts_contact_id_subject ON contacts_contact (id, subject_id)",
    "ALTER TABLE contacts_contact ADD CONSTRAINT contacts_contact_id_subject UNIQUE USING INDEX "
    "contacts_contact_id_subject",
    "ALTER TABLE documents_document ADD CONSTRAINT documents_document_contact_same_subject FOREIGN KEY "
    "(contact_id, subject_id) REFERENCES contacts_contact (id, subject_id) ON DELETE SET NULL (contact_id) NOT "
    "VALID",
    "ALTER TABLE documents_document VALIDATE CONSTRAINT documents_document_contact_same_subject",
]

BACKWARD = [
    "ALTER TABLE documents_document DROP CONSTRAINT IF EXISTS documents_document_contact_same_subject",
    "ALTER TABLE contacts_contact DROP CONSTRAINT IF EXISTS contacts_contact_id_subject",
]


class Migration(migrations.Migration):
    atomic = False

    dependencies = [("documents", "0002_worker_pending"), ("contacts", "0001_initial")]

    operations = [migrations.RunSQL(FORWARD, BACKWARD)]
