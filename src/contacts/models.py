from django.db import models
from django.utils.translation import gettext_lazy as _

from core.sealed import SealedTextField

ROLES = [
    ("psychotherapy", _("Psychotherapy")),
    ("psychiatry", _("Psychiatry")),
    ("gp", _("General practice")),
    ("specialist", _("Specialist doctor")),
    ("clinic", _("Clinic")),
    ("lab", _("Laboratory")),
    ("pharmacy", _("Pharmacy")),
    ("therapy", _("Other therapy (physio, occupational ...)")),
    ("crisis", _("Crisis service")),
    ("private", _("Private person")),
    ("other", _("Other")),
]


class Contact(models.Model):
    """An entry of the person's address book (ADR-0043). The details are not
    encrypted; the relation is protected like all health data: only the
    person's own rows (Row-Level Security), in the data database without
    names of the person.

    Linked to a professional's account (``linked``: their pseudonym): name and
    details then come from their account, and ``seen`` keeps what the person
    last saw, so a change can be pointed out."""

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    role = models.CharField(max_length=20, choices=ROLES, default="other")
    name = models.CharField(max_length=120)
    organisation = models.CharField(max_length=120, blank=True, default="")
    phone = models.CharField(max_length=40, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    address = models.CharField(max_length=200, blank=True, default="")
    note = SealedTextField(max_length=500)  # encrypted (DA-14): the details above are a deliberate exception (ADR-0043)
    in_crisis_plan = models.BooleanField(default=False)
    linked = models.UUIDField(null=True, blank=True)  # the professional's subject (pseudonym)
    seen = models.JSONField(default=dict)  # the professional's details as last seen
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "contacts_contact"
        ordering = ["name"]
