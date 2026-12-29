"""
Changes to the catalogue that wait for a second account (ADR-0143). The approval is optional: an account with
all permissions switches it on (``CataloguePolicy``); then every change of a building block or theme is asked for
by one administration account and approved or rejected by another one with the right to approve. The states
themselves live in the data database (``core.BlockState``).
"""

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class CataloguePolicy(models.Model):
    """One row: whether changes of the catalogue need a second account."""

    approval_required = models.BooleanField(_("changes need the approval of a second account"), default=False)
    changed_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "modules_catalogue_policy"
        verbose_name = _("catalogue settings")
        permissions = [
            ("switch_block", _("Activate, deactivate and withdraw building blocks and themes")),
            ("install_block", _("Install and delete building blocks and themes")),
            ("approve_block", _("Approve or reject changes of building blocks and themes asked for by others")),
        ]

    @classmethod
    def get(cls) -> "CataloguePolicy":
        return cls.objects.get_or_create(pk=1)[0]


class BlockRequest(models.Model):
    ACTIONS = [
        ("install", _("install")),
        ("activate", _("activate")),
        ("deactivate", _("deactivate")),
        ("withdraw", _("withdraw")),
        ("uninstall", _("delete")),
        ("update", _("update")),
        ("uninstall_with_blocks", _("delete with its own building blocks")),
        ("approval_off", _("no longer ask for approval")),
    ]
    WAITING, APPROVED, REJECTED, CANCELLED = "waiting", "approved", "rejected", "cancelled"
    DECISIONS = [
        (WAITING, _("waiting")),
        (APPROVED, _("approved")),
        (REJECTED, _("rejected")),
        (CANCELLED, _("cancelled")),
    ]

    kind = models.CharField(max_length=10)  # "module", "theme" or "policy"
    key = models.CharField(max_length=40)
    action = models.CharField(max_length=30, choices=ACTIONS)
    asked_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    asked_at = models.DateTimeField(auto_now_add=True)
    decision = models.CharField(max_length=10, choices=DECISIONS, default=WAITING)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "modules_block_request"
        ordering = ["-asked_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["kind", "key"], condition=models.Q(decision="waiting"), name="block_request_one_waiting"
            )
        ]
