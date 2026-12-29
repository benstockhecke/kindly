import uuid

from django.db import models
from django.utils.translation import gettext_lazy as _

HOMEWORK, MEASURE, QUESTIONNAIRE, TRAINING, PACKAGE = "homework", "measure", "questionnaire", "training", "package"
KINDS = [
    (HOMEWORK, _("Task")),
    (MEASURE, _("Measuring")),
    (QUESTIONNAIRE, _("Questionnaire")),
    (TRAINING, _("Training plan")),
    (PACKAGE, _("Package of modules")),
]
from core.suggestions import DECLINED, ORIGINS, SUGGESTED  # noqa: E402 - one vocabulary (DA-27)

ACTIVE, ENDED = "active", "ended"
STATUSES = [(SUGGESTED, _("waiting")), (ACTIVE, _("accepted")), (DECLINED, _("declined")), (ENDED, _("ended"))]


class Task(models.Model):
    """A task of the person's plan (ADR-0051): something to do now and then
    (a skill to practise, a walk), a value to measure at given times for a
    while (e.g. blood pressure for 14 days), or a questionnaire every few
    days. The person makes their own or accepts a professional's suggestion;
    an accepted task brings its reminder.

    Title and note are encrypted. ``done_days`` holds the days the person
    ticked a task off, so the one who suggested it sees how it goes without
    reading anything else."""

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    uid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    kind = models.CharField(max_length=20, choices=KINDS)
    box = models.JSONField()  # {"title", "note"}
    spec = models.JSONField(default=dict)  # measure: {"concept"}; questionnaire: {"key", "every"}
    times = models.JSONField(default=list)  # ["08:00"]
    weekdays = models.JSONField(default=list)  # [] every day
    start = models.DateField()
    end = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUSES, default=ACTIVE)
    origin = models.CharField(max_length=20, default="self", choices=[(o, o) for o in ORIGINS])
    suggested_by = models.UUIDField(null=True, blank=True)
    done_days = models.JSONField(default=list)
    # "How was it?" after a training session (Zielgruppen Z5, ADR-0127): {"2026-12-09": {"effort": 0-10,
    # "mood": 0-4}}. Numbers only; the one who suggested the plan sees them with the days done.
    feedback = models.JSONField(default=dict, blank=True, db_default=models.Value({}, models.JSONField()))
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "careplan_task"
        # Business rules in the database too (DA-06, ADR-0114).
        constraints = [
            models.CheckConstraint(
                condition=models.Q(end__isnull=True) | models.Q(start__lte=models.F("end")), name="careplan_task_order"
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=[SUGGESTED, ACTIVE, DECLINED, ENDED]), name="careplan_task_status"
            ),
            models.CheckConstraint(
                condition=models.Q(origin__in=["self", "professional", "assistant"]), name="careplan_task_origin"
            ),
        ]
