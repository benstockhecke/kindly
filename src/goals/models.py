import uuid

from django.db import models


class Goal(models.Model):
    """A goal for a value (ADR-0055): reach ``target`` (from above or below),
    optionally by a day. Plain numbers, the person's own rows."""

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    concept = models.CharField(max_length=64)
    target = models.FloatField()
    start_value = models.FloatField(null=True, blank=True)
    by_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "goal"
        constraints = [models.UniqueConstraint(fields=["subject", "concept"], name="goal_one_per_value")]


class Experiment(models.Model):
    """A self-experiment (N-of-1, ADR-0055): a change one tries for some days,
    compared with the days before on chosen values. What is tried is free
    text and so encrypted."""

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    uid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    box = models.JSONField()  # {"title", "change", "note"}
    outcomes = models.JSONField(default=list)  # concept codes
    start = models.DateField()
    days = models.PositiveSmallIntegerField(default=14)
    baseline_days = models.PositiveSmallIntegerField(default=14)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "experiment"
        # Business rules in the database too (DA-06, ADR-0114).
        constraints = [
            models.CheckConstraint(condition=models.Q(days__gt=0), name="experiment_days"),
        ]
