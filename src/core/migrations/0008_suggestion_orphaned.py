"""
DB-07, DA-20 (data architecture review 2026-12-08, ADR-0114): a suggestion
whose sender deleted their account is no longer open. The foreign keys of
planner and careplan set ``suggested_by`` to NULL; this trigger function then
ends the suggestion ("declined"), in the same row, so it needs no access to
other rows (the referential action bypasses Row-Level Security, a second
query would not).
"""

from django.db import migrations

FUNCTION = """CREATE OR REPLACE FUNCTION kindly_suggestion_orphaned() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      IF OLD.suggested_by IS NOT NULL AND NEW.suggested_by IS NULL AND NEW.status = 'suggested' THEN
        NEW.status := 'declined';
      END IF;
      RETURN NEW;
    END $$"""


class Migration(migrations.Migration):
    dependencies = [("core", "0007_checks")]
    operations = [migrations.RunSQL([FUNCTION], ["DROP FUNCTION IF EXISTS kindly_suggestion_orphaned()"])]
