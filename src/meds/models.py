import uuid

from django.db import models
from django.db.models import Value
from django.utils.translation import gettext_lazy as _

FORMS = [
    ("tablet", _("Tablet or capsule")),
    ("drops", _("Drops or liquid")),
    ("powder", _("Powder")),
    ("spray", _("Spray or inhaler")),
    ("injection", _("Injection")),
    ("patch", _("Patch or ointment")),
    ("other", _("Other")),
]
MEDICATION, SUPPLEMENT = "medication", "supplement"
KINDS = [(MEDICATION, _("Medication")), (SUPPLEMENT, _("Supplement"))]
TAKEN, SKIPPED, EFFECT = "taken", "skipped", "effect"


class Medication(models.Model):
    """A medication of the person (ADR-0049). Name, strength, dose, reason and
    note are free text and so encrypted (``box``, core.notes); the times of
    intake come with a reminder (kind "medication")."""

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    uid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    box = models.JSONField()  # {"name", "strength", "dose", "reason", "note"}
    form = models.CharField(max_length=20, choices=FORMS, default="tablet")
    kind = models.CharField(max_length=12, choices=KINDS, default=MEDICATION, db_default=MEDICATION)  # ADR-0063
    remind = models.BooleanField(default=True, db_default=True)  # at the times of intake; off: only the plan
    times = models.JSONField(default=list)  # ["08:00", "20:00"]; empty with as_needed
    as_needed = models.BooleanField(default=False)
    # "taken unless I say otherwise" (request, 2026-12-15: once a time of intake has passed, kindly enters it as
    # taken, marked ``assumed``; the person only says when it was forgotten. From ``assumed_from`` on, never before.
    assume_taken = models.BooleanField(default=False, db_default=False)
    assumed_from = models.DateField(null=True, blank=True)
    start = models.DateField(null=True, blank=True)
    end = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "meds_medication"
        # Business rules in the database too (DA-06, ADR-0114).
        constraints = [
            models.CheckConstraint(
                condition=models.Q(start__isnull=True)
                | models.Q(end__isnull=True)
                | models.Q(start__lte=models.F("end")),
                name="meds_medication_order",
            ),
        ]


class MedicationEvent(models.Model):
    """Taken or skipped (for a time of the plan, or as needed), or a side
    effect with its strength (0-3) and an encrypted description."""

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    medication = models.ForeignKey(Medication, on_delete=models.DB_CASCADE, related_name="events")
    kind = models.CharField(max_length=10, choices=[(TAKEN, TAKEN), (SKIPPED, SKIPPED), (EFFECT, EFFECT)])
    day = models.DateField()
    slot = models.CharField(max_length=5, blank=True, default="")  # the planned time, "" as needed
    at = models.DateTimeField()
    strength = models.PositiveSmallIntegerField(null=True, blank=True)
    box = models.JSONField(null=True, blank=True)  # {"text"} for a side effect
    assumed = models.BooleanField(default=False, db_default=False)  # entered by kindly, not by the person

    class Meta:
        db_table = "meds_event"
        indexes = [models.Index(fields=["medication", "day"], name="meds_event_day")]
        # One answer per planned intake (DA-03): a double click or a second
        # device replaces the answer instead of adding one.
        constraints = [
            models.UniqueConstraint(
                fields=["medication", "day", "slot"],
                condition=models.Q(kind__in=[TAKEN, SKIPPED]) & ~models.Q(slot=""),
                name="meds_event_once",
            ),
            models.CheckConstraint(condition=models.Q(kind__in=[TAKEN, SKIPPED, EFFECT]), name="meds_event_kind"),
            models.CheckConstraint(
                condition=models.Q(strength__isnull=True) | models.Q(strength__lte=3), name="meds_event_strength"
            ),
        ]


class MedicationPhoto(models.Model):
    """A photo of the package (ADR-0064), one per medication or supplement,
    encrypted like a document (ADR-0044): a random key per photo, that key
    encrypted with the key for notes. Without metadata, at most 1600 px."""

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    medication = models.OneToOneField(Medication, on_delete=models.DB_CASCADE, related_name="photo")
    uid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    mime = models.CharField(max_length=20)
    size = models.PositiveIntegerField()
    key_box = models.JSONField()
    nonce = models.BinaryField()
    content = models.BinaryField()
    # What the worker read on the package (ADR-0065): {"status": "pending" |
    # "done" | "failed", "box": the lines, encrypted}.
    reading = models.JSONField(default=dict, db_default=Value({}, models.JSONField()))
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "meds_photo"
        # The worker's search over all persons (DA-21, ZUG-11): only the waiting ones are in the index.
        indexes = [
            models.Index(
                fields=["created_at"], condition=models.Q(reading__status="pending"), name="meds_photo_pending"
            )
        ]


class MedicationLookup(models.Model):
    """Looking up the active ingredient of a product on the web (ADR-0065):
    the web process asks, the worker searches (only it may reach the
    internet). Only the product name is sent; query and result encrypted."""

    PENDING, FOUND, NONE, FAILED, UNAVAILABLE = "pending", "found", "none", "failed", "unavailable"

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    # empty: a product by the barcode's PZN, for a form not saved yet (ADR-0174); box {"pzn", "name", "form", ...}
    medication = models.OneToOneField(
        Medication, on_delete=models.DB_CASCADE, related_name="lookup", null=True, blank=True
    )
    uid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    status = models.CharField(
        max_length=12, default=PENDING, choices=[(s, s) for s in (PENDING, FOUND, NONE, FAILED, UNAVAILABLE)]
    )
    box = models.JSONField()  # {"query", "active", "strength", "sources": [{"title", "url"}]}
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "meds_lookup"
        # Business rules in the database too (DA-06, ADR-0114).
        constraints = [
            models.CheckConstraint(
                condition=models.Q(status__in=["pending", "found", "none", "failed", "unavailable"]),
                name="meds_lookup_status",
            ),
        ]
