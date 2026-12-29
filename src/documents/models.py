import uuid

from django.db import models
from django.utils.translation import gettext_lazy as _

from core.sealed import SealedTextField

CATEGORIES = [
    ("lab", _("Laboratory report")),
    ("letter", _("Doctor's letter")),
    ("finding", _("Finding or imaging")),
    ("prescription", _("Prescription or referral")),
    ("certificate", _("Certificate")),
    ("other", _("Other")),
]


class Document(models.Model):
    """An uploaded document (ADR-0044), encrypted: a random key per document
    encrypts the file (ChaCha20-Poly1305); that key and the note are stored
    encrypted with the key for notes (core.notes), so the web process (to show
    it) and the worker (to read laboratory values) can open it, the database
    and its backups cannot."""

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    uid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    category = models.CharField(max_length=20, choices=CATEGORIES, default="other")
    title = SealedTextField(max_length=200)  # encrypted (DA-14): it may name a person; never the file name
    issued_on = models.DateField(null=True, blank=True)
    contact = models.ForeignKey(
        "contacts.Contact", null=True, blank=True, on_delete=models.DB_SET_NULL, related_name="+"
    )
    mime = models.CharField(max_length=40)
    size = models.PositiveIntegerField()
    key_box = models.JSONField()  # {"kid", "nonce", "ct"}: {"key", "note"} encrypted
    nonce = models.BinaryField()
    content = models.BinaryField()
    # Reading laboratory values (ADR-0044): what the worker found, for the
    # person to confirm; never stored as values on its own.
    extraction = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "documents_document"
        ordering = ["-issued_on", "-created_at"]
        # The worker's search over all persons (DA-21, ZUG-11): only the waiting ones are in the index.
        indexes = [
            models.Index(
                fields=["created_at"], condition=models.Q(extraction__status="pending"), name="documents_pending"
            )
        ]
