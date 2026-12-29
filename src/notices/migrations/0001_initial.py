"""Announcements and who closed them (ADR-0146)."""

import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = [("accounts", "0029_person_group"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]

    operations = [
        migrations.CreateModel(
            name="Announcement",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=120, verbose_name="title")),
                ("text", models.TextField(blank=True, default="", max_length=2000, verbose_name="text")),
                (
                    "kind",
                    models.CharField(
                        choices=[("info", "Information"), ("maintenance", "Maintenance"), ("important", "Important")],
                        default="info",
                        max_length=12,
                        verbose_name="kind",
                    ),
                ),
                (
                    "display",
                    models.CharField(
                        choices=[("banner", "Strip above the page"), ("window", "Window that has to be closed")],
                        default="banner",
                        max_length=8,
                        verbose_name="shown as",
                    ),
                ),
                ("starts_at", models.DateTimeField(default=django.utils.timezone.now, verbose_name="from")),
                ("ends_at", models.DateTimeField(blank=True, null=True, verbose_name="until")),
                (
                    "audience",
                    models.CharField(
                        choices=[
                            ("all", "Everybody"),
                            ("persons", "Personal accounts"),
                            ("professionals", "Professional accounts"),
                            ("groups", "Members of groups"),
                        ],
                        default="all",
                        max_length=14,
                        verbose_name="for whom",
                    ),
                ),
                ("public", models.BooleanField(default=False, verbose_name="also on the sign-in page")),
                ("dismissible", models.BooleanField(default=True, verbose_name="can be closed")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("changed_at", models.DateTimeField(auto_now=True)),
                (
                    "groups",
                    models.ManyToManyField(
                        blank=True, related_name="+", to="accounts.persongroup", verbose_name="groups"
                    ),
                ),
            ],
            options={
                "verbose_name": "announcement",
                "verbose_name_plural": "announcements",
                "db_table": "notices_announcement",
                "ordering": ["-starts_at"],
                "permissions": [("switch_maintenance", "Switch the maintenance mode on and off")],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(
                            ("ends_at__isnull", True), ("ends_at__gt", models.F("starts_at")), _connector="OR"
                        ),
                        name="announcement_ends_after_start",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            models.Q(("display", "window"), _negated=True), ("dismissible", True), _connector="OR"
                        ),
                        name="announcement_window_closable",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("public", False), ("audience", "all"), _connector="OR"),
                        name="announcement_public_for_all",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="Dismissal",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("at", models.DateTimeField(auto_now_add=True)),
                (
                    "announcement",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="dismissals",
                        to="notices.announcement",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE, related_name="+", to=settings.AUTH_USER_MODEL
                    ),
                ),
            ],
            options={
                "db_table": "notices_dismissal",
                "constraints": [models.UniqueConstraint(fields=("announcement", "user"), name="dismissal_once")],
            },
        ),
    ]
