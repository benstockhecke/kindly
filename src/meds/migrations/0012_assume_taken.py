from django.db import migrations, models


class Migration(migrations.Migration):
    """Taken unless the person says otherwise (request, 2026-12-15, ADR-0049 addendum)."""

    dependencies = [("meds", "0011_barcode_lookup")]

    operations = [
        migrations.AddField(
            model_name="medication",
            name="assume_taken",
            field=models.BooleanField(db_default=False, default=False),
        ),
        migrations.AddField(
            model_name="medication",
            name="assumed_from",
            field=models.DateField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="medicationevent",
            name="assumed",
            field=models.BooleanField(db_default=False, default=False),
        ),
    ]
