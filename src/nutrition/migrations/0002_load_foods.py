"""Fills kindly's food database from nutrition/data (BLS 4.0, Ciqual 2025, ADR-0089)."""

from django.db import migrations


def load(apps, schema_editor):
    from nutrition.loader import load as fill

    fill(apps.get_model("nutrition", "Food"))


class Migration(migrations.Migration):
    dependencies = [("nutrition", "0001_initial")]
    operations = [migrations.RunPython(load, migrations.RunPython.noop)]
