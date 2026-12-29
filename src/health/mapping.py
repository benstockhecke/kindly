"""
Mappers: from raw records to the common model (ADR-0015, layer 2).

A mapper is a pure function ``payload, record -> Result`` registered for
one source and data type with a version. It decides what a raw record
*means*; this module does the rest, the same for every source:

* converts units to the concept's canonical unit (``Concept.alt_units``),
* drops values outside the concept's plausible range and reports them as
  warnings (a silent change of meaning at the source, e.g. lb instead of kg,
  shows up here instead of as wrong data),
* replaces whatever the record produced before, in one transaction, with
  the raw record locked (``SELECT … FOR UPDATE``): two translations of the
  same record at the same time (a double save, a remap during an entry)
  run one after the other, and the second finds nothing left to do. Every
  row it writes carries its position (``ordinal``), unique per raw record,
  so the database itself refuses a second copy (DA-02),
* records ``mapped_version`` / ``mapped_sha256`` on the raw record, so that
  only new or changed records, or records of a mapper with a new version,
  are translated again (``map_pending``).

Free text (titles, notes, descriptions) is never copied into the model, and
neither is anything identifying (names, profile pictures, GPS positions).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, datetime

from django.db import transaction
from django.db.models import F, Q

from core import signals
from core.routers import DATABASE

logger = logging.getLogger("kindly.mapping")

BATCH = 200
DELETED = "deleted"


@dataclass
class Obs:
    concept: str
    value: float
    day: date
    unit: str = ""  # empty: already in the concept's unit
    start: datetime | None = None
    end: datetime | None = None
    tz: str = ""
    detail: dict = field(default_factory=dict)


@dataclass
class Ep:
    kind: str
    day: date
    start: datetime | None = None
    end: datetime | None = None
    tz: str = ""
    detail: dict = field(default_factory=dict)
    observations: list[Obs] = field(default_factory=list)


@dataclass
class Result:
    provenance: str
    episodes: list[Ep] = field(default_factory=list)
    observations: list[Obs] = field(default_factory=list)


@dataclass(frozen=True)
class Mapper:
    source: str
    data_type: str
    version: int
    func: object

    @property
    def key(self) -> str:
        return f"{self.source}/{self.data_type}@{self.version}"


# --- Helpers for the mappers of the source modules (ADR-0030) ---


def number(value):
    """A number, or None for anything else (bool, text, missing)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value


def aware_time(value) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else None


def day_of(value) -> date | None:
    try:
        return date.fromisoformat(value[:10]) if isinstance(value, str) else None
    except ValueError:
        return None


def add(target: list, concept: str, value, day: date, **kwargs):
    if number(value) is not None:
        target.append(Obs(concept, value, day, **kwargs))


MAPPERS: dict[tuple[str, str], Mapper] = {}


def mapper(source: str, data_type: str, version: int):
    def register(func):
        MAPPERS[(source, data_type)] = Mapper(source, data_type, version, func)
        return func

    return register


class Concepts:
    """The catalogue, loaded once per pass."""

    def __init__(self):
        from .models import Concept

        self.by_code = Concept.objects.in_bulk()

    def get(self, code: str):
        return self.by_code[code]  # KeyError: a mapper names a code that is not in the catalogue (a bug)


def _convert(concept, obs: Obs, warnings: list[str], key: str) -> float | None:
    try:
        value = concept.to_canonical(float(obs.value), obs.unit)
    except (KeyError, TypeError, ValueError):
        warnings.append(f"{key}: unknown unit for {concept.code}")
        return None
    if not concept.plausible(value):
        warnings.append(f"{key}: {concept.code} outside the plausible range")
        return None
    return value


def apply(record, concepts: Concepts) -> list[str]:
    """Translate one raw record (replacing earlier results). Returns warnings."""
    from .models import Episode, Observation

    found = MAPPERS.get((record.source, record.data_type))
    warnings: list[str] = []
    Episode.objects.filter(raw_record=record).delete()  # takes their observations with them
    Observation.objects.filter(raw_record=record).delete()
    if found is not None and record.deleted_at is None:
        result = found.func(record.payload, record)
        common = {
            "subject_id": record.subject_id,
            "raw_record": record,
            "source": record.source,
            "mapper": found.key,
            "provenance": result.provenance,
        }

        def observation(obs: Obs, episode=None):
            concept = concepts.get(obs.concept)
            value = _convert(concept, obs, warnings, found.key)
            if value is None:
                return None
            return Observation(
                **common,
                concept=concept,
                episode=episode,
                value=value,
                original_value=float(obs.value),
                original_unit=obs.unit or concept.unit,
                start=obs.start,
                end=obs.end,
                tz=obs.tz,
                day=obs.day,
                detail=obs.detail,
            )

        rows = []
        for number, ep in enumerate(result.episodes):
            episode = Episode.objects.create(
                **common,
                kind=concepts.get(ep.kind),
                start=ep.start,
                end=ep.end,
                tz=ep.tz,
                day=ep.day,
                detail=ep.detail,
                ordinal=number,
            )
            rows += [o for o in (observation(x, episode) for x in ep.observations) if o is not None]
        rows += [o for o in (observation(x) for x in result.observations) if o is not None]
        for number, row in enumerate(rows):
            row.ordinal = number
        Observation.objects.bulk_create(rows)
    record.mapped_version = found.key if found else ""
    # A record deleted at the source counts as its own state: deleting it
    # removes what it produced, restoring it translates it again.
    record.mapped_sha256 = DELETED if record.deleted_at is not None else record.payload_sha256
    record.save(update_fields=["mapped_version", "mapped_sha256"])
    return warnings


def stale(record) -> bool:
    """The same question as ``pending`` for one loaded record."""
    found = MAPPERS.get((record.source, record.data_type))
    if found is None:
        return False
    if record.mapped_version != found.key:
        return True
    return record.mapped_sha256 != (DELETED if record.deleted_at is not None else record.payload_sha256)


def pending(queryset):
    """Records whose translation is missing or out of date."""
    condition = Q(pk__in=[])
    for (source, data_type), found in MAPPERS.items():
        stale = (
            ~Q(mapped_version=found.key)
            | (Q(deleted_at__isnull=True) & ~Q(mapped_sha256=F("payload_sha256")))
            | (Q(deleted_at__isnull=False) & ~Q(mapped_sha256=DELETED))
        )
        condition |= Q(source=source, data_type=data_type) & stale
    return queryset.filter(condition)


def map_pending(queryset, limit: int | None = None) -> tuple[int, list[str]]:
    """Translate the pending records of ``queryset`` (caller sets the subject
    context). Returns (records translated, warnings).

    Pages through the pending records by primary key (keyset: each search
    starts after the last record seen, so it never reads the done ones
    again, ZUG-02). Each record is locked before it is translated; one that
    someone else translated meanwhile is skipped (DA-02)."""
    from sources.models import RawRecord

    concepts = Concepts()
    done, warnings, subject_id, last = 0, [], None, 0
    while limit is None or done < limit:
        batch = list(pending(queryset).filter(pk__gt=last).order_by("pk").values_list("pk", flat=True)[:BATCH])
        if not batch:
            break
        last = batch[-1]
        # One transaction per page (DA-04: no transaction over a person's whole history), each record
        # in its own savepoint, so one broken record keeps the others.
        with transaction.atomic(using=DATABASE):
            for pk in batch:
                if limit is not None and done >= limit:
                    break
                record = None
                try:
                    with transaction.atomic(using=DATABASE):
                        record = RawRecord.objects.select_for_update().filter(pk=pk).first()
                        if record is None or not stale(record):
                            continue  # translated by someone else while we waited, or not ours to lock
                        subject_id = record.subject_id
                        warnings += apply(record, concepts)
                except Exception as exc:  # noqa: BLE001 - one broken record must not stop the others
                    if isinstance(exc, KeyError) or record is None:
                        raise  # a mapper names a code missing from the catalogue (a bug), or the lock failed
                    logger.warning("mapper %s failed: %s", record.source + "/" + record.data_type, type(exc).__name__)
                    warnings.append(f"{record.source}/{record.data_type}: mapper failed")
                    found = MAPPERS.get((record.source, record.data_type))
                    type(record).objects.filter(pk=record.pk).update(
                        mapped_version=found.key if found else "",
                        mapped_sha256=DELETED if record.deleted_at is not None else record.payload_sha256,
                    )
                done += 1
    if warnings:
        logger.warning("mapping: %d warning(s), e.g. %s", len(warnings), warnings[0])
    if done:
        signals.changed(subject_id)  # the daily analyses follow new data
    return done, warnings
