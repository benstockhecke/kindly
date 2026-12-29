"""The waiting list of the public pages (Zielgruppen Z0.4, ADR-0122), in the accounts database."""

import public.models
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = []

    operations = [
        migrations.CreateModel(
            name="WaitlistEntry",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("email", models.EmailField(max_length=254)),
                ("topic", models.CharField(blank=True, default="", max_length=40)),
                ("token", models.CharField(default=public.models._token, editable=False, max_length=40, unique=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("confirmed_at", models.DateTimeField(blank=True, null=True)),
            ],
            options={
                "db_table": "public_waitlist",
                "constraints": [models.UniqueConstraint(fields=("email", "topic"), name="public_waitlist_once")],
            },
        ),
    ]
