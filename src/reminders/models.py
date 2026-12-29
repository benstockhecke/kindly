import uuid

from django.db import models

DONE, DISMISSED, MAILED = "done", "dismissed", "mailed"


class Reminder(models.Model):
    """A reminder (ADR-0048): at given times on given weekdays, for a kind of
    thing (a check-in in the diary, a medication, a task of the plan, a
    questionnaire, or an own text). What it is about is read from the thing
    itself (``kind`` and ``ref``); an own text is encrypted (``box``)."""

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    uid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    kind = models.CharField(max_length=20)
    ref = models.CharField(max_length=64, blank=True, default="")
    box = models.JSONField(null=True, blank=True)
    times = models.JSONField(default=list)  # ["08:00", "20:00"]
    weekdays = models.JSONField(default=list)  # [] every day, else 0 (Monday) .. 6
    start = models.DateField(null=True, blank=True)
    end = models.DateField(null=True, blank=True)
    by_email = models.BooleanField(default=False)
    active = models.BooleanField(default=True)
    module_paused = models.BooleanField(default=False, db_default=False)  # ADR-0058: its module is switched off
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "reminder"
        # Business rules in the database too (DA-06, ADR-0114).
        constraints = [
            models.CheckConstraint(
                condition=models.Q(start__isnull=True)
                | models.Q(end__isnull=True)
                | models.Q(start__lte=models.F("end")),
                name="reminder_order",
            ),
        ]


class ReminderMark(models.Model):
    """One occurrence (day and time) that is done, put aside or was mailed."""

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    reminder = models.ForeignKey(Reminder, on_delete=models.DB_CASCADE, related_name="marks")
    day = models.DateField()
    time = models.CharField(max_length=5)
    state = models.CharField(max_length=10)
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "reminder_mark"
        constraints = [
            models.UniqueConstraint(fields=["reminder", "day", "time", "state"], name="reminder_mark_once"),
            models.CheckConstraint(condition=models.Q(state__in=[DONE, DISMISSED, MAILED]), name="reminder_mark_state"),
        ]
