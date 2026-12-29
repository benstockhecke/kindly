"""
Reports from the beta (ADR-0074): what someone noticed, in their own words,
with the page they were on and, if they agreed, an image of that page.

Lives in the accounts database: a report belongs to an account (to ask back)
and goes with it when the account is deleted. The page image can show health
values; it is only kept for SNAPSHOT_DAYS and only readable with the right
"feedback.view_feedback".
"""

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

SNAPSHOT_DAYS = 90


class Feedback(models.Model):
    NEW, PLANNED, DONE, DECLINED = "new", "planned", "done", "declined"
    STATES = [(NEW, _("new")), (PLANNED, _("planned")), (DONE, _("done")), (DECLINED, _("not planned"))]
    BUG, IDEA = "bug", "idea"
    KINDS = [("", _("not sorted")), (BUG, _("error")), (IDEA, _("wish or idea"))]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.DB_CASCADE, related_name="feedback")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    text = models.TextField(_("message"), max_length=3000)
    path = models.CharField(_("page"), max_length=500, blank=True, default="")
    viewport = models.CharField(_("window"), max_length=20, blank=True, default="")
    user_agent = models.CharField(_("browser"), max_length=300, blank=True, default="")
    version = models.CharField(_("version"), max_length=40, blank=True, default="")
    simple = models.BooleanField(_("simple view"), default=False)
    # The page as the person saw it: its HTML, gzip-compressed, without
    # scripts, form values and hidden fields (feedback.js). Removed after
    # SNAPSHOT_DAYS by the housekeeping.
    snapshot = models.BinaryField(null=True, blank=True, editable=False)
    scroll = models.PositiveIntegerField(default=0, editable=False)
    status = models.CharField(_("status"), max_length=10, choices=STATES, default=NEW, db_index=True)
    kind = models.CharField(_("kind"), max_length=10, choices=KINDS, blank=True, default="")
    note = models.TextField(_("internal note"), blank=True, default="", max_length=3000)
    # The issue it was taken over into (ADR-0074, by hand, cleaned).
    issue = models.PositiveIntegerField(_("issue number"), null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("report")
        verbose_name_plural = _("reports")

    def __str__(self) -> str:
        return self.text[:60]
