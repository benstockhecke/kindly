"""Pseudonym and deletion marker (ADR-0008).

Three steps, the usual way to add a unique column to a table that may
already have rows: add it nullable, give every row its own random value,
then make it unique and required.
"""

import uuid

from django.db import migrations, models


def assign_subjects(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    for user in User.objects.using(schema_editor.connection.alias).filter(subject_id__isnull=True):
        user.subject_id = uuid.uuid4()
        user.save(update_fields=["subject_id"])


class Migration(migrations.Migration):
    dependencies = [("accounts", "0001_initial")]

    operations = [
        migrations.AddField(
            model_name="user",
            name="subject_id",
            field=models.UUIDField(editable=False, null=True),
        ),
        migrations.RunPython(assign_subjects, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="user",
            name="subject_id",
            field=models.UUIDField(default=uuid.uuid4, editable=False, unique=True),
        ),
        migrations.AddField(
            model_name="user",
            name="deletion_requested_at",
            field=models.DateTimeField(blank=True, editable=False, null=True),
        ),
    ]
