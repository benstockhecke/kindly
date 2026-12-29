"""
Announcements (ADR-0146): what the administration wants people to know, e.g. a maintenance ahead. Shown as a strip
above the page or as a window, from a start until an end, to everybody, to personal or professional accounts or
to members of groups; optionally on the sign-in page too. In the accounts database (who closed one is about an
account).
"""

from __future__ import annotations

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class Announcement(models.Model):
    INFO, MAINTENANCE, IMPORTANT = "info", "maintenance", "important"
    KINDS = [(INFO, _("Information")), (MAINTENANCE, _("Maintenance")), (IMPORTANT, _("Important"))]
    BANNER, WINDOW = "banner", "window"
    DISPLAYS = [(BANNER, _("Strip above the page")), (WINDOW, _("Window that has to be closed"))]
    ALL, PERSONS, PROFESSIONALS, GROUPS = "all", "persons", "professionals", "groups"
    AUDIENCES = [
        (ALL, _("Everybody")),
        (PERSONS, _("Personal accounts")),
        (PROFESSIONALS, _("Professional accounts")),
        (GROUPS, _("Members of groups")),
    ]

    title = models.CharField(_("title"), max_length=120)
    text = models.TextField(_("text"), max_length=2000, blank=True, default="")
    kind = models.CharField(_("kind"), max_length=12, choices=KINDS, default=INFO)
    display = models.CharField(_("shown as"), max_length=8, choices=DISPLAYS, default=BANNER)
    starts_at = models.DateTimeField(_("from"), default=timezone.now)
    ends_at = models.DateTimeField(_("until"), null=True, blank=True)
    audience = models.CharField(_("for whom"), max_length=14, choices=AUDIENCES, default=ALL)
    groups = models.ManyToManyField("accounts.PersonGroup", blank=True, related_name="+", verbose_name=_("groups"))
    public = models.BooleanField(_("also on the sign-in page"), default=False)
    dismissible = models.BooleanField(_("can be closed"), default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    changed_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "notices_announcement"
        ordering = ["-starts_at"]
        verbose_name = _("announcement")
        verbose_name_plural = _("announcements")
        permissions = [("switch_maintenance", "Switch the maintenance mode on and off")]
        constraints = [
            models.CheckConstraint(
                condition=Q(ends_at__isnull=True) | Q(ends_at__gt=models.F("starts_at")),
                name="announcement_ends_after_start",
            ),
            # a window is always closed with "Understood"; only a strip may stay
            models.CheckConstraint(
                condition=~Q(display="window") | Q(dismissible=True), name="announcement_window_closable"
            ),
            # before signing in nobody has an account type or groups
            models.CheckConstraint(condition=Q(public=False) | Q(audience="all"), name="announcement_public_for_all"),
        ]

    def __str__(self) -> str:
        return self.title

    def running(self, now=None) -> bool:
        now = now or timezone.now()
        return self.starts_at <= now and (self.ends_at is None or now < self.ends_at)

    def state(self, now=None) -> str:
        now = now or timezone.now()
        return "running" if self.running(now) else "planned" if self.starts_at > now else "over"


class Dismissal(models.Model):
    """That a person closed an announcement, so it is not shown to them again. Deleted with the account."""

    announcement = models.ForeignKey(Announcement, on_delete=models.CASCADE, related_name="dismissals")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "notices_dismissal"
        constraints = [models.UniqueConstraint(fields=["announcement", "user"], name="dismissal_once")]
