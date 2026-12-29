import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="CataloguePolicy",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                (
                    "approval_required",
                    models.BooleanField(default=False, verbose_name="changes need the approval of a second account"),
                ),
                ("changed_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "verbose_name": "catalogue settings",
                "db_table": "modules_catalogue_policy",
                "permissions": [
                    ("switch_block", "Activate, deactivate and withdraw building blocks and themes"),
                    ("install_block", "Install and delete building blocks and themes"),
                    ("approve_block", "Approve or reject changes of building blocks and themes asked for by others"),
                ],
            },
        ),
        migrations.CreateModel(
            name="BlockRequest",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("kind", models.CharField(max_length=10)),
                ("key", models.CharField(max_length=40)),
                (
                    "action",
                    models.CharField(
                        choices=[
                            ("install", "install"),
                            ("activate", "activate"),
                            ("deactivate", "deactivate"),
                            ("withdraw", "withdraw"),
                            ("uninstall", "delete"),
                            ("update", "update"),
                            ("approval_off", "no longer ask for approval"),
                        ],
                        max_length=20,
                    ),
                ),
                ("asked_at", models.DateTimeField(auto_now_add=True)),
                (
                    "decision",
                    models.CharField(
                        choices=[
                            ("waiting", "waiting"),
                            ("approved", "approved"),
                            ("rejected", "rejected"),
                            ("cancelled", "cancelled"),
                        ],
                        default="waiting",
                        max_length=10,
                    ),
                ),
                ("decided_at", models.DateTimeField(blank=True, null=True)),
                (
                    "asked_by",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "decided_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "modules_block_request",
                "ordering": ["-asked_at"],
                "constraints": [
                    models.UniqueConstraint(
                        condition=models.Q(("decision", "waiting")),
                        fields=("kind", "key"),
                        name="block_request_one_waiting",
                    )
                ],
            },
        ),
    ]
