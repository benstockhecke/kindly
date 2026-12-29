"""
Schicht 5 (ADR-0017): the analysis data basis and the analysis orders.

Both are health data under the pseudonym, with the same Row-Level Security as
the rest (migration 0002).
"""

from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.utils.translation import gettext_lazy as _

from core.sealed import SealedTextField


class FeatureValue(models.Model):
    """One value of one feature on one day ("long" format: a new feature
    needs no migration). Derived from the common model and rebuilt before
    every analysis order (analysis/data.py)."""

    subject = models.ForeignKey(
        "core.Subject", on_delete=models.DB_CASCADE, related_name="+", db_index=False
    )  # covered by feature_value_day (DA-21)
    feature = models.CharField(max_length=80)
    day = models.DateField()
    value = models.FloatField()
    version = models.PositiveIntegerField()

    class Meta:
        db_table = "feature_value"
        constraints = [models.UniqueConstraint(fields=["subject", "feature", "day"], name="feature_value_day")]


class AnalysisRun(models.Model):
    """An order: a recipe with parameters, done by the worker. Keeps what is
    needed to repeat it (recipe, versions, period)."""

    class Status(models.TextChoices):
        QUEUED = "queued", _("waiting")
        RUNNING = "running", _("running")
        DONE = "done", _("done")
        FAILED = "failed", _("failed")

    class Requester(models.TextChoices):
        PERSON = "person", _("you")
        SERVICE = "service", _("a service user")
        AUTO = "auto", _("%(brand)s (daily)")

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    recipe = models.CharField(max_length=60)
    recipe_version = models.PositiveIntegerField()
    params = models.JSONField(default=dict)
    requested_by = models.CharField(max_length=20, choices=Requester.choices, default=Requester.PERSON)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.QUEUED)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    data_from = models.DateField(null=True, blank=True)
    data_to = models.DateField(null=True, blank=True)
    result = models.JSONField(default=dict, blank=True)
    error = models.CharField(max_length=300, blank=True, default="")

    class Meta:
        db_table = "analysis_run"
        indexes = [models.Index(fields=["status", "created_at"], name="analysis_run_queue")]
        constraints = [
            models.UniqueConstraint(
                fields=["subject", "recipe"],
                condition=models.Q(requested_by="auto", status__in=["queued", "running"]),
                name="analysis_run_auto_open",
            ),
            models.CheckConstraint(
                condition=models.Q(data_from__isnull=True)
                | models.Q(data_to__isnull=True)
                | models.Q(data_from__lte=models.F("data_to")),
                name="analysis_run_period",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=["queued", "running", "done", "failed"]), name="analysis_run_status"
            ),
            models.CheckConstraint(
                condition=models.Q(requested_by__in=["person", "service", "auto"]), name="analysis_run_requester"
            ),
        ]


class Board(models.Model):
    """A tab of the analysis workspace (ADR-0021): the person's own choice of
    periods and charts, as JSON (analysis/boards.py checks it). Holds codes of
    values only, never values; still the person's data, under the same
    Row-Level Security."""

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    name = SealedTextField(max_length=60)  # encrypted (DA-14): e.g. "stay in hospital"
    position = models.PositiveIntegerField(default=0)
    config = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "analysis_board"
        ordering = ["position", "id"]


class TrendList(models.Model):
    """The trends a person watches (ADR-0026): values with their period, as
    plain JSON [{"code", "days"}], checked by ``trendlist.clean``."""

    subject = models.OneToOneField("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    items = models.JSONField(default=list)
    # From how many standard deviations a trend is striking (ADR-0027),
    # one of methods.STRIKING_SIZES.
    striking_size = models.FloatField(default=0.5, db_default=0.5)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "analysis_trend_list"


class AnalysisSchedule(models.Model):
    """When kindly does the daily analyses of a person next (ADR-0027):
    every night at the hour set in the administration, and soon after new
    data arrived. The worker may read the times of all persons (policy
    ``worker_schedule``), as with the sync schedule, never their data."""

    subject = models.OneToOneField("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    due_at = models.DateTimeField()
    last_run_at = models.DateTimeField(null=True, blank=True)
    # What the stored features were last computed from (analysis.data.data_mark, DA-11).
    features_mark = models.CharField(max_length=64, blank=True, default="", db_default="")

    class Meta:
        db_table = "analysis_schedule"
        indexes = [models.Index(fields=["due_at"], name="analysis_schedule_due")]


class NamedPeriod(models.Model):
    """A stretch of time the person named (ADR-0028), e.g. "holiday 2026", to
    pick it again in the explore tab and on the workspace tabs."""

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    name = SealedTextField(max_length=60)  # encrypted (DA-14): e.g. "stay in hospital"
    start = models.DateField()
    end = models.DateField()

    class Meta:
        db_table = "analysis_named_period"
        ordering = ["-start", "id"]
        # Business rules in the database too (DA-06, ADR-0114).
        constraints = [
            models.CheckConstraint(condition=models.Q(start__lte=models.F("end")), name="named_period_order"),
        ]


# --- Connections backed by studies (ADR-0156) ---------------------------------------------------------------------
# Knowledge, nothing about any person: shared by everybody, without row-level security. Filled from
# analysis/evidence.json after every migrate (analysis.evidence.load); the file is the source, reviewed in git.


class Study(models.Model):
    """A qualified study: meta-analysis, systematic review, guideline, randomised trial or large cohort."""

    META, REVIEW, GUIDELINE, RCT, COHORT = "meta", "review", "guideline", "rct", "cohort"
    KINDS = (
        (META, _("meta-analysis")),
        (REVIEW, _("systematic review")),
        (GUIDELINE, _("guideline")),
        (RCT, _("randomised controlled trial")),
        (COHORT, _("large cohort study")),
    )

    doi = models.CharField(max_length=200, unique=True)
    pmid = models.CharField(max_length=20, blank=True, default="")
    kind = models.CharField(max_length=12, choices=KINDS)
    citation = models.CharField(max_length=300)
    title = models.TextField()
    year = models.PositiveSmallIntegerField()
    population = models.TextField(blank=True, default="")
    finding = models.TextField()

    class Meta:
        db_table = "analysis_study"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(kind__in=["meta", "review", "guideline", "rct", "cohort"]),
                name="analysis_study_kind",
            )
        ]

    @property
    def url(self) -> str:
        return f"https://doi.org/{self.doi}"


class Evidence(models.Model):
    """A connection between values that studies establish: the first side (codes or families) goes with the second
    ``lags`` days later (empty: slow co-movement over weeks), in ``direction`` (+1 more with more, -1 with less)."""

    DAY, WEEKS, LONG = "day", "weeks", "long-term"

    key = models.SlugField(max_length=80, unique=True)
    first = ArrayField(models.CharField(max_length=80))
    second = ArrayField(models.CharField(max_length=80))
    lags = ArrayField(models.PositiveSmallIntegerField(), default=list, blank=True)
    ordered = models.BooleanField(default=True)
    direction = models.SmallIntegerField()
    timescale = models.CharField(max_length=10, choices=((DAY, DAY), (WEEKS, WEEKS), (LONG, LONG)))
    claim_en = models.TextField()
    claim_de = models.TextField()
    studies = models.ManyToManyField(Study, related_name="evidence", db_table="analysis_evidence_study")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "analysis_evidence"
        constraints = [
            models.CheckConstraint(condition=models.Q(direction__in=[-1, 1]), name="analysis_evidence_direction")
        ]
