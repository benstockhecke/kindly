"""
The common model across all sources (ADR-0007, ADR-0015).

Layer 3 of four: raw data (unchanged, per source) -> mappers (per source
and data type, versioned) -> **this** (one language, one entry per source)
-> linking and views (duplicates, precedence, daily values).

* ``Concept``: the catalogue. What a quantity *means* (code from LOINC or
  kindly's own system, unit in UCUM, plausible range, areas) is data, not
  schema: a new quantity is a new entry, not a migration.
* ``Observation`` (Messwert): a value of a concept at a time or over a period.
* ``Episode``: something with a beginning and an end that contains
  observations (a training, a night's sleep).

Every entry points to the raw record it was derived from and names the
mapper version; the whole model can be recomputed from the raw data at any
time. All in the data database under the pseudonym, protected by Row-Level
Security like the raw data (migration 0002).
"""

from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.utils.translation import get_language
from django.utils.translation import gettext_lazy as _


class Provenance(models.TextChoices):
    """How a value came about; also the default precedence (first wins)."""

    LAB = "lab", _("laboratory")
    MEDICAL_DEVICE = "medical_device", _("medical device")
    WEARABLE = "wearable", _("wearable")
    APP = "app", _("app")
    ESTIMATE = "estimate", _("estimate or calculation")
    SELF = "self", _("own statement")


PROVENANCE_ORDER = [p.value for p in Provenance]


class Concept(models.Model):
    class Kind(models.TextChoices):
        QUANTITY = "quantity", _("number with unit")
        EPISODE = "episode", _("episode")

    code = models.CharField(max_length=64, primary_key=True)  # "loinc:4548-4", "kindly:cpap.ahi"
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.QUANTITY)
    name_de = models.CharField(max_length=120)
    name_en = models.CharField(max_length=120)
    unit = models.CharField(max_length=30, blank=True, default="")  # UCUM, canonical
    # Other units accepted on entry: {"mmol/mol": [factor, offset]} -> canonical = value * factor + offset
    alt_units = models.JSONField(default=dict, blank=True)
    decimals = models.PositiveSmallIntegerField(default=1)
    plausible_min = models.FloatField(null=True, blank=True)
    plausible_max = models.FloatField(null=True, blank=True)
    domains = ArrayField(models.CharField(max_length=20), default=list)
    # Offered for manual entry, and in which group ("lab").
    entry_group = models.CharField(max_length=20, blank=True, default="")
    # Entries shipped with kindly (health.catalog) are kept up to date by
    # every migrate and cannot be changed in the administration.
    managed = models.BooleanField(default=False)

    class Meta:
        db_table = "concept"
        ordering = ["name_de"]
        # Business rules in the database too (DA-06, ADR-0114).
        constraints = [
            models.CheckConstraint(
                condition=models.Q(plausible_min__isnull=True)
                | models.Q(plausible_max__isnull=True)
                | models.Q(plausible_min__lte=models.F("plausible_max")),
                name="concept_plausible",
            ),
        ]

    def __str__(self) -> str:
        return self.name

    @property
    def name(self) -> str:
        return self.name_de if (get_language() or "de").startswith("de") else self.name_en

    @property
    def system(self) -> str:
        return self.code.split(":", 1)[0]

    def to_canonical(self, value: float, unit: str) -> float:
        if not unit or unit == self.unit:
            return value
        factor, offset = self.alt_units[unit]
        return value * factor + offset

    def plausible(self, value: float) -> bool:
        return (self.plausible_min is None or value >= self.plausible_min) and (
            self.plausible_max is None or value <= self.plausible_max
        )


class _Derived(models.Model):
    """Common fields of everything derived from a raw record."""

    # No index of its own: the indexes (subject, …) of each table cover it (DA-21).
    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+", db_index=False)
    raw_record = models.ForeignKey("sources.RawRecord", on_delete=models.DB_CASCADE, related_name="+")
    source = models.CharField(max_length=50)
    mapper = models.CharField(max_length=80)  # "garmin/sleep@1"
    provenance = models.CharField(max_length=20, choices=Provenance.choices)
    start = models.DateTimeField(null=True, blank=True)  # UTC; empty for values that only have a day
    end = models.DateTimeField(null=True, blank=True)
    tz = models.CharField(max_length=64, blank=True, default="")  # IANA zone, if known
    day = models.DateField()  # the day it counts for, in the source's own sense
    detail = models.JSONField(default=dict, blank=True)  # structured extras, never free text
    # Position in what the mapper returned, unique per raw record: a second
    # copy of the same translation fails in the database (DA-02). Empty for
    # rows written before 2026-12-08; they are replaced at the next remap.
    ordinal = models.SmallIntegerField(null=True, blank=True)

    class Meta:
        abstract = True


class Episode(_Derived):
    # DO_NOTHING: the database itself refuses to delete a concept that is in use.
    kind = models.ForeignKey(Concept, on_delete=models.DO_NOTHING, related_name="+", db_column="kind")

    class Meta:
        db_table = "episode"
        indexes = [models.Index(fields=["subject", "kind", "start"], name="episode_kind_time")]
        constraints = [
            models.UniqueConstraint(
                fields=["raw_record", "ordinal"], condition=models.Q(ordinal__isnull=False), name="episode_once"
            ),
            models.CheckConstraint(
                condition=models.Q(start__isnull=True)
                | models.Q(end__isnull=True)
                | models.Q(start__lte=models.F("end")),
                name="episode_order",
            ),
        ]


class Observation(_Derived):
    concept = models.ForeignKey(Concept, on_delete=models.DO_NOTHING, related_name="+", db_column="concept")
    episode = models.ForeignKey(
        Episode, null=True, blank=True, on_delete=models.DB_CASCADE, related_name="observations"
    )
    value = models.FloatField()  # in the concept's unit
    original_value = models.FloatField()
    original_unit = models.CharField(max_length=30, blank=True, default="")

    class Meta:
        db_table = "observation"
        indexes = [
            models.Index(fields=["subject", "concept", "day"], name="observation_concept_day"),
            models.Index(fields=["subject", "day"], name="observation_day"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["raw_record", "ordinal"], condition=models.Q(ordinal__isnull=False), name="observation_once"
            ),
            models.CheckConstraint(
                condition=models.Q(start__isnull=True)
                | models.Q(end__isnull=True)
                | models.Q(start__lte=models.F("end")),
                name="observation_order",
            ),
        ]


class EpisodeLink(models.Model):
    """Layer 4 (ADR-0016): the person's own decision about two episodes,
    always above the chosen method: "not part of this group" (rejected) or
    "these belong together" (joined). Automatic groups are computed when
    shown and never stored (health/linking.py).

    Decisions name the *raw records* (stable), not the episodes (recreated
    when the model is recomputed), so they survive recomputation and a change
    of method. ``first`` is always the smaller id."""

    class Decision(models.TextChoices):
        REJECTED = "rejected", _("not together (your decision)")
        JOINED = "joined", _("together (your decision)")

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    kind = models.CharField(max_length=20, db_default="training")  # linking.KINDS key, also a sharing area
    first = models.ForeignKey("sources.RawRecord", on_delete=models.DB_CASCADE, related_name="+")
    second = models.ForeignKey("sources.RawRecord", on_delete=models.DB_CASCADE, related_name="+")
    decision = models.CharField(max_length=10, choices=Decision.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "episode_link"
        constraints = [
            models.UniqueConstraint(fields=["first", "second"], name="episode_link_pair"),
            models.CheckConstraint(condition=models.Q(first__lt=models.F("second")), name="episode_link_order"),
            models.CheckConstraint(
                condition=models.Q(decision__in=["rejected", "joined"]), name="episode_link_decision"
            ),
        ]


class LinkingChoice(models.Model):
    """Which linking method a person uses for a kind of episode, and its
    parameters (ADR-0016). Without a row the kind's default applies."""

    subject = models.ForeignKey("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    kind = models.CharField(max_length=20)  # linking.KINDS key, also a sharing area
    method = models.CharField(max_length=40)
    params = models.JSONField(default=dict, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "linking_choice"
        constraints = [models.UniqueConstraint(fields=["subject", "kind"], name="linking_choice_kind")]


class SourcePriority(models.Model):
    """Which source counts first per area when several deliver the same
    value (ADR-0030): {area: [sources]}. Without a row: the basic rule."""

    subject = models.OneToOneField("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    order = models.JSONField(default=dict)

    class Meta:
        db_table = "health_source_priority"


class MonthView(models.Model):
    """The values the person chose for the month calendar (ADR-0028), kept
    in the account so they hold on every device."""

    subject = models.OneToOneField("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    codes = models.JSONField(default=list)

    class Meta:
        db_table = "health_month_view"


class ChartAxes(models.Model):
    """How the person set the value axes of the charts (request, 2026-12-08; ADR-0120): per value its
    lower and upper end and how many grid lines, kept in the account so they hold on every device.
    ``axes``: {"<value code>[|<transform>]": {"low": float, "high": float, "div": "coarse"|"fine"|"finer"}}."""

    subject = models.OneToOneField("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    axes = models.JSONField(default=dict)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "health_chart_axes"


# --- The catalogue, kept per process (DA-10, ADR-0115) ---------------------------------------------
#
# Pages loaded the whole catalogue up to three times per request. It changes
# only with a migration or an edit in the administration, so each process
# keeps it for a minute; an edit in this process clears it at once.

CATALOGUE_SECONDS = 60
_catalogue: dict = {"at": 0.0, "concepts": None}


def catalogue() -> dict:
    """{code: Concept}, like ``Concept.objects.in_bulk()``; treat it as read-only."""
    import time

    now = time.monotonic()
    if _catalogue["concepts"] is None or now - _catalogue["at"] > CATALOGUE_SECONDS:
        _catalogue["concepts"], _catalogue["at"] = Concept.objects.in_bulk(), now
    return _catalogue["concepts"]


def forget_catalogue(**kwargs) -> None:
    _catalogue["concepts"] = None


models.signals.post_save.connect(forget_catalogue, sender=Concept, dispatch_uid="health-catalogue-saved")
models.signals.post_delete.connect(forget_catalogue, sender=Concept, dispatch_uid="health-catalogue-deleted")
