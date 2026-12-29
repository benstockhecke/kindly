"""ADR-0174: a product looked up by the PZN of its barcode, before the medication is saved."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("meds", "0010_intake_records")]

    operations = [
        migrations.AlterField(
            model_name="medicationlookup",
            name="medication",
            field=models.OneToOneField(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.DB_CASCADE,
                related_name="lookup",
                to="meds.medication",
            ),
        ),
    ]
