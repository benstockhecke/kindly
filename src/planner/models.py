import uuid

from django.db import models
from django.utils.translation import gettext_lazy as _

KINDS = [
    ("appointment", _("Appointment")),
    ("activity", _("Activity")),
    ("routine", _("Routine")),
    ("rest", _("Rest")),
    ("other", _("Other")),
]
from core.suggestions import ASSISTANT, DECLINED, PROFESSIONAL, SELF, SUGGESTED, TOPIC  # noqa: E402 - one vocabulary (DA-27)

PLANNED, DONE, SKIPPED = "planned", "done", "skipped"
STATUSES = [
    (PLANNED, _("planned")),
    (SUGGESTED, _("suggested")),
    (DECLINED, _("declined")),
    (DONE, _("done")),
    (SKIPPED, _("did not happen")),
]
# A topic's own suggestion for the week (TOPIC, Zielgruppen Z1: strength training in the menopause), never a
# duty: it waits like any suggestion until the person takes it or declines it.
ORIGINS = [
    (SELF, _("myself")),
    (PROFESSIONAL, _("therapist")),
    (ASSISTANT, _("assistant")),
    (TOPIC, _("%(brand)s, from your topic")),
]


class PlanEntry(models.Model):
    """An entry of the week plan (ADR-0045): an appointment, an activity, a
    routine, a rest. Not daily values: the structure of a week.

    Prepared for suggestions: an entry made by a therapist or a future
    assistant (``origin``, ``suggested_by``: their pseudonym) starts as
    "suggested" and becomes part of the plan only when the person accepts it.
    Title and note are free text and so encrypted (core.notes)."""

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    uid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    kind = models.CharField(max_length=20, choices=KINDS, default="other")
    box = models.JSONField()  # {"title", "note"} encrypted
    day = models.DateField()  # the day, or the first day of a weekly routine
    start = models.TimeField(null=True, blank=True)
    end = models.TimeField(null=True, blank=True)
    weekly = models.BooleanField(default=False)
    origin = models.CharField(max_length=20, choices=ORIGINS, default=SELF)
    suggested_by = models.UUIDField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUSES, default=PLANNED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "planner_entry"
        ordering = ["day", "start"]
        # Business rules in the database too (DA-06, ADR-0114).
        constraints = [
            models.CheckConstraint(
                condition=models.Q(status__in=[PLANNED, SUGGESTED, DECLINED, DONE, SKIPPED]),
                name="planner_entry_status",
            ),
            models.CheckConstraint(
                condition=models.Q(origin__in=[SELF, PROFESSIONAL, ASSISTANT, TOPIC]), name="planner_entry_origin"
            ),
        ]


class Involvement(models.Model):
    """Whether an appointment of a shared calendar concerns the person (request, 2026-12-18, ADR-0191): assessed by
    the assistant from the person's own description of the calendar, or set by the person. Only the appointment's
    id and a fingerprint of what was assessed (title, calendar, description): no title, no text."""

    MODEL, PERSON = "model", "person"

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    uid = models.CharField(max_length=300)  # the appointment's id at the source (planner.external)
    fingerprint = models.CharField(max_length=64, blank=True, default="")
    involves = models.BooleanField()
    by = models.CharField(max_length=10)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "planner_involvement"
        constraints = [
            models.UniqueConstraint(fields=["subject", "uid"], name="planner_involvement_once"),
            models.CheckConstraint(condition=models.Q(by__in=["model", "person"]), name="planner_involvement_by"),
        ]


class LoadRules(models.Model):
    """Beginnings of titles whose appointments never count as load (request, 2026-12-20: "Duschen", "Abendroutine" …:
    daily routines that happen anyway and rather hold time than make the day longer). One row per person; the
    beginnings are free text and so encrypted (core.notes), like the plan's titles."""

    subject = models.OneToOneField("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    box = models.JSONField()  # {"rules": [{"start", "why", "by", "at"}]} encrypted
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "planner_load_rules"
