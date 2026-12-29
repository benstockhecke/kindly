import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0003_pwned"),
    ]

    operations = [
        migrations.CreateModel(
            name="Job",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("kind", models.CharField(max_length=40)),
                ("ref", models.CharField(max_length=64)),
                ("priority", models.SmallIntegerField(default=0)),
                ("due_at", models.DateTimeField()),
                ("status", models.CharField(default="queued", max_length=10)),
                ("attempts", models.PositiveSmallIntegerField(default=0)),
                ("last_error", models.CharField(blank=True, default="", max_length=100)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("started_at", models.DateTimeField(blank=True, null=True)),
                (
                    "subject",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.DB_CASCADE,
                        related_name="+",
                        to="core.subject",
                    ),
                ),
            ],
            options={
                "db_table": "worker_job",
                "indexes": [models.Index(fields=["status", "due_at"], name="worker_job_due")],
                "constraints": [models.UniqueConstraint(fields=("kind", "ref"), name="worker_job_once")],
            },
        ),
    ]
