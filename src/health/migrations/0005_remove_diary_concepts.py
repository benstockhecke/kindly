"""The diary was removed again (ADR-0018, withdrawn): drop its catalogue
entries, which the catalogue sync never deletes by itself. Nothing refers
to them (no entries were ever made outside synthetic tests)."""

from django.db import migrations

CODES = [
    "kindly:self.stress",
    "kindly:self.mood",
    "kindly:self.energy",
    "kindly:self.sleep_quality",
    "kindly:self.caffeine",
    "kindly:self.alcohol",
    "kindly:self.ill",
]


def drop(apps, schema_editor):
    apps.get_model("health", "Concept").objects.using(schema_editor.connection.alias).filter(code__in=CODES).delete()


class Migration(migrations.Migration):
    dependencies = [("health", "0004_linking_security")]
    operations = [migrations.RunPython(drop, migrations.RunPython.noop)]
