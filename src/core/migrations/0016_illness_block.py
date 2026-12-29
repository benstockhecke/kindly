"""The building block "Cold and fever" (ADR-0164) ships with the code: installed and active, like everything shipped
as code (ADR-0143); each person still switches it on."""

from django.db import migrations


def install(apps, schema_editor):
    BlockState = apps.get_model("core", "BlockState")
    BlockState.objects.using(schema_editor.connection.alias).bulk_create(
        [BlockState(kind="module", key="illness")], ignore_conflicts=True
    )


def remove(apps, schema_editor):
    BlockState = apps.get_model("core", "BlockState")
    BlockState.objects.using(schema_editor.connection.alias).filter(kind="module", key="illness").delete()


class Migration(migrations.Migration):
    dependencies = [("core", "0015_ops_event")]

    operations = [migrations.RunPython(install, remove)]
