"""
ADR-0044: documents can be shared by kind (``document_categories``) or one
by one (``documents``), with accounts only, never by guest link. Only the
sharing person changes these columns (guard trigger); a document is readable
under the same rule as all shared data: an active share of its subject to
the viewing account.
"""

from django.contrib.postgres.fields import ArrayField
from django.db import migrations, models

import importlib

_previous = importlib.import_module("sharing.migrations.0007_only_values")
ACCOUNT, GUARD = _previous.ACCOUNT, _previous.GUARD

NEW_GUARD = GUARD.format(
    new_extra=", NEW.limited_domains, NEW.only_values, NEW.document_categories, NEW.documents",
    old_extra=", OLD.limited_domains, OLD.only_values, OLD.document_categories, OLD.documents",
)
OLD_GUARD = _previous.NEW_GUARD

READ = f"""CREATE POLICY shared_read ON documents_document FOR SELECT TO kindly_web
    USING (subject_id = kindly_current_viewing_subject_id() AND EXISTS (
      SELECT 1 FROM share s WHERE {ACCOUNT.format(table="documents_document")}
        AND (documents_document.category = ANY(s.document_categories) OR documents_document.uid = ANY(s.documents))))"""


class Migration(migrations.Migration):
    dependencies = [("sharing", "0007_only_values"), ("documents", "0002_worker_pending")]

    operations = [
        migrations.AddField(
            model_name="share",
            name="document_categories",
            field=ArrayField(models.CharField(max_length=20), blank=True, default=list),
        ),
        migrations.AddField(
            model_name="share", name="documents", field=ArrayField(models.UUIDField(), blank=True, default=list)
        ),
        migrations.RunSQL([NEW_GUARD, READ], [OLD_GUARD, "DROP POLICY IF EXISTS shared_read ON documents_document"]),
    ]
