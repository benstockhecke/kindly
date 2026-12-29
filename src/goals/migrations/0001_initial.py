"""Goals and self-experiments (ADR-0055): own rows only."""

import uuid

import django.db.models.deletion
from django.db import migrations, models

from core.isolation import backward, forward


class Migration(migrations.Migration):
    initial = True
    dependencies = [("core", "0003_pwned")]

    operations = [
        migrations.CreateModel(
            name="Goal",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("concept", models.CharField(max_length=64)),
                ("target", models.FloatField()),
                ("start_value", models.FloatField(blank=True, null=True)),
                ("by_date", models.DateField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "subject",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={"db_table": "goal"},
        ),
        migrations.AddConstraint(
            model_name="goal",
            constraint=models.UniqueConstraint(fields=("subject", "concept"), name="goal_one_per_value"),
        ),
        migrations.CreateModel(
            name="Experiment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("uid", models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
                ("box", models.JSONField()),
                ("outcomes", models.JSONField(default=list)),
                ("start", models.DateField()),
                ("days", models.PositiveSmallIntegerField(default=14)),
                ("baseline_days", models.PositiveSmallIntegerField(default=14)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "subject",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.DB_CASCADE, related_name="+", to="core.subject"
                    ),
                ),
            ],
            options={"db_table": "experiment"},
        ),
        migrations.RunSQL(forward("goal") + forward("experiment"), backward("experiment") + backward("goal")),
    ]
