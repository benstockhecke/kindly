"""ADR-0058: areas paused because the person switched their modules off.
Only the sharing person changes the column (guard trigger)."""

import importlib

from django.contrib.postgres.fields import ArrayField
from django.db import migrations, models

_base = importlib.import_module("sharing.migrations.0007_only_values")
_previous = importlib.import_module("sharing.migrations.0008_documents")
NEW_GUARD = _base.GUARD.format(
    new_extra=", NEW.limited_domains, NEW.only_values, NEW.document_categories, NEW.documents, NEW.paused_domains",
    old_extra=", OLD.limited_domains, OLD.only_values, OLD.document_categories, OLD.documents, OLD.paused_domains",
)


class Migration(migrations.Migration):
    dependencies = [("sharing", "0012_share_note")]

    operations = [
        migrations.AddField(
            model_name="share",
            name="paused_domains",
            field=ArrayField(models.CharField(max_length=20), blank=True, default=list),
        ),
        migrations.RunSQL([NEW_GUARD], [_previous.NEW_GUARD]),
    ]
