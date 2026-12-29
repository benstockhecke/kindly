"""
DA-29 / ZUG-10 (data architecture review 2026-12-08, ADR-0115): the device a
raw record names (Garmin's deviceId) as a column, so finding device changes
reads no payload. Existing records are filled once here; the owner sees rows
only in a subject's context (FORCE), so FORCE is lifted for this statement,
inside this migration's transaction.
"""

from django.db import migrations, models

FILL = """
ALTER TABLE raw_record NO FORCE ROW LEVEL SECURITY;
UPDATE raw_record SET device = left(payload->>'deviceId', 64)
 WHERE source = 'garmin' AND payload ? 'deviceId' AND coalesce(payload->>'deviceId', '') <> '';
ALTER TABLE raw_record FORCE ROW LEVEL SECURITY;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("sources", "0017_indexes"),
    ]

    operations = [
        migrations.AddField(
            model_name="rawrecord",
            name="device",
            field=models.CharField(blank=True, db_default="", default="", max_length=64),
        ),
        migrations.RunSQL(FILL, migrations.RunSQL.noop),
    ]
