"""
DA-20 (data architecture review 2026-12-08, ADR-0114): a contact linked to a
professional's account loses the link when that account is deleted (D1 found
no dangling link on kindly-dev). The contact itself stays, with what was seen.
"""

from django.db import migrations

FORWARD = [
    """ALTER TABLE contacts_contact ADD CONSTRAINT contacts_contact_linked FOREIGN KEY (linked)
       REFERENCES subject (id) ON DELETE SET NULL NOT VALID""",
    "ALTER TABLE contacts_contact VALIDATE CONSTRAINT contacts_contact_linked",
]
BACKWARD = ["ALTER TABLE contacts_contact DROP CONSTRAINT IF EXISTS contacts_contact_linked"]


class Migration(migrations.Migration):
    atomic = False

    dependencies = [("contacts", "0001_initial"), ("core", "0002_subject")]

    operations = [migrations.RunSQL(FORWARD, BACKWARD)]
