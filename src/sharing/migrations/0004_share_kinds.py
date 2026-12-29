"""Invitation or time-limited link, and what a share shows besides the
areas (ADR-0033). Existing shares keep showing what they showed before."""

import django.contrib.postgres.fields
from django.db import migrations, models

ROLES = [
    ("doctor", "Doctor"),
    ("therapist", "Therapist"),
    ("nutrition", "Nutrition counsellor"),
    ("trainer", "Trainer"),
    ("care", "Nursing or care"),
    ("partner", "Partner"),
    ("family", "Family"),
    ("friend", "Friend"),
]


class Migration(migrations.Migration):
    dependencies = [
        ("sharing", "0003_alter_share_domains"),
    ]

    operations = [
        migrations.AddField(
            model_name="share",
            name="kind",
            field=models.CharField(
                choices=[("account", "invitation to an account"), ("link", "link for a limited time")],
                default="account",
                max_length=10,
            ),
        ),
        migrations.AlterField(
            model_name="share",
            name="grantee_hmac",
            field=models.CharField(blank=True, db_index=True, default="", max_length=64),
        ),
        migrations.AddField(
            model_name="share",
            name="token_hash",
            field=models.CharField(blank=True, db_index=True, default="", max_length=64),
        ),
        migrations.AddField(
            model_name="share", name="code_hash", field=models.CharField(blank=True, default="", max_length=128)
        ),
        migrations.AddField(model_name="share", name="failed_attempts", field=models.PositiveIntegerField(default=0)),
        migrations.AddField(
            model_name="share",
            name="items",
            field=django.contrib.postgres.fields.ArrayField(
                base_field=models.CharField(max_length=20), default=list, size=None
            ),
        ),
        migrations.AlterField(
            model_name="share",
            name="role",
            field=models.CharField(choices=ROLES, max_length=20, verbose_name="relation"),
        ),
        migrations.RunSQL("UPDATE share SET items = ARRAY['values', 'sources']", migrations.RunSQL.noop),
    ]
