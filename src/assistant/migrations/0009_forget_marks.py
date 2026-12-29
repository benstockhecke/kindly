"""
DA-23 (data architecture review 2026-12-08, ADR-0116): confirmed statements no
longer keep the marks of the keys that found them (they linked a person's
research across entries, also after their account was deleted).
"""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("assistant", "0008_indexes")]
    operations = [
        migrations.RunSQL("UPDATE assistant_knowledge SET seen_by = '' WHERE sightings >= 2", migrations.RunSQL.noop)
    ]
