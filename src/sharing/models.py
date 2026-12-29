"""
Sharing data with people a person chooses (ADR-0014, section 2).

All in the data database, under pseudonyms (ADR-0008): a share links the
subject who shares (``subject``) to the subject who may read (``grantee``).
Until the person who may read signs in, only a keyed hash of their email
address is known (``grantee_hmac``); their address never enters this
database. Row-Level Security (migration 0002) decides who sees what:

* the sharing person sees and manages their shares;
* the reading person sees shares to them;
* their data is readable only inside an explicit viewing context
  (``sharing.context.viewing``) and only for the shared areas, until the
  share expires or is revoked.
"""

import uuid
from datetime import timedelta

from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.db.models import Value
from django.utils.translation import gettext_lazy as _

from core.sealed import SealedTextField

from .domains import DOMAINS, ROLES

ACCOUNT, LINK = "account", "link"
KINDS = [(ACCOUNT, _("invitation to an account")), (LINK, _("link for a limited time"))]
MAX_CODE_ATTEMPTS = 10


class Share(models.Model):
    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")  # who shares
    # ADR-0033: to a person with an account (until ended), or as a link with
    # an access code for a limited time, without an account (guest).
    kind = models.CharField(max_length=10, choices=KINDS, default=ACCOUNT, db_default=ACCOUNT)
    # DB-07, DA-20 (ADR-0114): when the recipient deletes their account the share stays as the sharing
    # person's record of their consent, ended (trigger kindly_share_grantee_gone).
    grantee = models.ForeignKey("core.Subject", null=True, blank=True, on_delete=models.DB_SET_NULL, related_name="+")
    grantee_hmac = models.CharField(max_length=64, db_index=True, blank=True, default="")
    # Links: sha256 of the token in the link; the access code hashed like a
    # password. Neither can be shown again. Too many wrong codes lock the link.
    token_hash = models.CharField(max_length=64, blank=True, default="", db_index=True, db_default="")
    code_hash = models.CharField(max_length=128, blank=True, default="", db_default="")
    failed_attempts = models.PositiveIntegerField(default=0, db_default=0)
    # What else is shown besides the areas (domains.ITEMS).
    items = ArrayField(
        models.CharField(max_length=20), default=list, db_default=Value([], ArrayField(models.CharField(max_length=20)))
    )
    # The sharing person's own note on whom this is for, e.g. a name.
    label = SealedTextField(_("for whom"), max_length=100)  # encrypted (DA-14): often a name
    role = models.CharField(_("relation"), max_length=20, choices=[(k, v[0]) for k, v in ROLES.items()])
    domains = ArrayField(models.CharField(max_length=20, choices=list(DOMAINS.items())))
    # ADR-0037: an area is shared whole (the default) unless it is listed in
    # ``limited_domains``; then only the values (concepts) in ``only_values``
    # that belong to it. Raw data of a limited area is never shown.
    limited_domains = ArrayField(
        models.CharField(max_length=20),
        default=list,
        blank=True,
        db_default=Value([], ArrayField(models.CharField(max_length=20))),
    )
    only_values = ArrayField(
        models.CharField(max_length=64),
        default=list,
        blank=True,
        db_default=Value([], ArrayField(models.CharField(max_length=64))),
    )
    # Documents (ADR-0044): by kind and one by one; accounts only.
    document_categories = ArrayField(
        models.CharField(max_length=20),
        default=list,
        blank=True,
        db_default=Value([], ArrayField(models.CharField(max_length=20))),
    )
    documents = ArrayField(
        models.UUIDField(), default=list, blank=True, db_default=Value([], ArrayField(models.UUIDField()))
    )
    # ADR-0058: areas the person shared but whose modules they switched off;
    # not readable (the policies read ``domains``), back when switched on.
    paused_domains = ArrayField(
        models.CharField(max_length=20),
        default=list,
        blank=True,
        db_default=Value([], ArrayField(models.CharField(max_length=20))),
    )
    valid_until = models.DateTimeField(_("until"), null=True, blank=True)  # empty: until revoked
    consent_version = models.CharField(max_length=40)
    # ADR-0036: the focus a professional asked for and the sharing person
    # approved: [{"code": concept, "reason": why}], in order. Empty: the
    # role's usual focus (sharing/profiles.py).
    focus = models.JSONField(default=list, blank=True, db_default=Value([], models.JSONField()))
    created_at = models.DateTimeField(auto_now_add=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    # ADR-0149: the sharing person can close the conversation with a professional; what was written stays.
    messages_off = models.BooleanField(default=False, db_default=False)

    class Meta:
        db_table = "share"
        indexes = [models.Index(fields=["grantee", "revoked_at"], name="share_grantee")]
        # Business rules in the database too (DA-06, ADR-0114).
        constraints = [
            models.CheckConstraint(condition=models.Q(kind__in=[ACCOUNT, LINK]), name="share_kind"),
            models.CheckConstraint(
                condition=models.Q(kind=ACCOUNT) | models.Q(valid_until__isnull=False), name="share_link_ends"
            ),
            # people close to the person: only a link of at most seven days; a caring relative: only an account
            # (ADR-0153). Ended shares stay as the record of the consent.
            models.CheckConstraint(
                condition=~models.Q(role__in=["partner", "family", "friend"])
                | models.Q(revoked_at__isnull=False)
                | models.Q(kind=LINK, valid_until__lte=models.F("created_at") + timedelta(days=7)),
                name="share_private_short_link",
            ),
            models.CheckConstraint(
                condition=~models.Q(role="relative") | models.Q(revoked_at__isnull=False) | models.Q(kind=ACCOUNT),
                name="share_relative_account",
            ),
        ]

    def is_active(self, now) -> bool:
        return (
            self.revoked_at is None
            and (self.valid_until is None or self.valid_until > now)
            and self.failed_attempts < MAX_CODE_ATTEMPTS
        )

    def shows(self, concept) -> bool:
        """Whether this share shows a value: the same rule as the database
        (sharing migration 0007)."""
        return any(
            d in self.domains and (d not in self.limited_domains or concept.code in self.only_values)
            for d in concept.domains or []
        )

    @property
    def with_account(self) -> bool:
        """To a person with an account (not a link)."""
        return self.kind == ACCOUNT

    @property
    def professional(self) -> bool:
        from .domains import PROFESSIONAL_ROLES

        return self.role in PROFESSIONAL_ROLES


MAX_FOCUS = 12
MAX_REASON = 200


class ShareRequest(models.Model):
    """A professional's request for their own focus (ADR-0036): the values
    in order, each with a reason. Written by the reading person, decided by
    the sharing person (Row-Level Security, migration 0006); at most one
    open request per share."""

    share = models.OneToOneField(Share, on_delete=models.DB_CASCADE, related_name="+")
    focus = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "share_request"


class ShareAccess(models.Model):
    """When the reading person looked at shared data (at most one entry per
    hour and share). The sharing person sees the latest."""

    share = models.ForeignKey(Share, on_delete=models.DB_CASCADE, related_name="+")
    viewed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "share_access"


class DataTypeDomain(models.Model):
    """Which data type of which source belongs to which area (from the
    adapters, rewritten after every migrate). No personal data."""

    source = models.CharField(max_length=50)
    data_type = models.CharField(max_length=50)
    domain = models.CharField(max_length=20)

    class Meta:
        db_table = "data_type_domain"
        constraints = [
            models.UniqueConstraint(fields=["source", "data_type", "domain"], name="data_type_domain_unique")
        ]


class ShareNote(models.Model):
    """A note of the sharing person for the one they share with, e.g. "for
    the next session" (ADR-0051). Encrypted (core.notes); readable by the
    reading person while the share is active (Row-Level Security)."""

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    share = models.ForeignKey(Share, on_delete=models.DB_CASCADE, related_name="+")
    box = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "share_note"


class Message(models.Model):
    """A message between a person and a professional they share with (ADR-0149). It belongs to the sharing person
    (``subject``), encrypted with their key (core.notes); the professional reads and writes while the share is
    active (Row-Level Security, migration 0025). Nobody changes a message afterwards; only "read" is set."""

    PERSON, GRANTEE = "person", "grantee"

    uid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    share = models.ForeignKey(Share, on_delete=models.DB_CASCADE, related_name="+")
    sender = models.CharField(max_length=8, choices=[(PERSON, PERSON), (GRANTEE, GRANTEE)])
    box = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "share_message"
        indexes = [
            models.Index(fields=["share", "-created_at"], name="share_message_share"),
            models.Index(fields=["subject", "sender", "read_at"], name="share_message_unread"),
        ]
        constraints = [
            models.CheckConstraint(condition=models.Q(sender__in=["person", "grantee"]), name="share_message_sender")
        ]
