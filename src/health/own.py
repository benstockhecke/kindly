"""
Manual entries (ADR-0039, ADR-0040): what the page "Manual entries", the
start page's quick entry and the profile (height) have in common.

Every entry is a raw record of the source "kindly" with one data type per
area (sharing an area shares exactly its own entries), translated at once
by the mappers in health/mappers.py like every other source.

Body measurements carry a "context" from the profile: the height, the
chosen equations (men or women) and the age. From it the mapper calculates
the waist-to-height ratio, body fat by the Navy equation (tape) and by
Jackson-Pollock (caliper). The context is stored with the entry, so a later
change of the profile does not change old results.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime

from django.contrib import messages
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from core.routers import DATABASE
from sources.models import RawRecord
from sources.sync import payload_hash

from .body import CALIPER_SITES
from .manual import (
    ACCOUNT,
    CALCULATED,
    ENTRY_AREAS,
    FAT_NAVY,
    FAT_SKINFOLD,
    HEIGHT,
    HIP,
    MEASUREMENT,
    NECK,
    SOURCE,
    WAIST,
    WAIST_HEIGHT,
    entry_type,
)
from .mapping import map_pending
from .models import Concept, Observation, catalogue
from .priority import area_of

DEVIATION = 0.2  # an own value this far from another source's value of the day is pointed out

# The body area in the order of the page: (group, codes).
SCALES = ("loinc:29463-7", "loinc:41982-0", "kindly:body.visceral_fat", "kindly:body.skeletal_muscle")
TAPE = (WAIST, NECK, HIP)
CALIPER = tuple(f"kindly:skinfold.{site}" for site in ("chest", "abdomen", "thigh", "triceps", "suprailiac"))
# Entered elsewhere or not at all: the height in the profile, the calculated
# values, two skinfolds no equation of kindly uses.
NOT_HERE = (HEIGHT, *CALCULATED, "kindly:skinfold.subscapular", "kindly:skinfold.midaxillary")
# Muscle soreness has its own body map on the start page (ADR-0081).
NOT_HERE += tuple(
    f"kindly:soreness.{m}"
    for m in (
        "max",
        "traps",
        "shoulders",
        "chest",
        "biceps",
        "triceps",
        "forearms",
        "abs",
        "upper_back",
        "lower_back",
        "glutes",
        "quads",
        "hamstrings",
        "calves",
    )
)
# Acute illness has its own page (ADR-0164).
NOT_HERE += tuple(f"kindly:illness.{k}" for k in ("general", "nose_throat", "chest", "stomach", "sick"))
# Shown first in their area: the values entered most often.
FIRST = (
    "loinc:41950-7",
    "kindly:training.duration",
    "kindly:training.distance",
    "loinc:40443-4",
    "kindly:hrv.night_rmssd",
    "kindly:stress.avg",
    "loinc:93832-4",
    "kindly:sleep.score",
    "kindly:cpap.usage",
    "kindly:cpap.ahi",
    "kindly:nutrition.energy",
)
AREAS = ["body", "activity", "training", "vitals", "stress", "sleep", "breathing", "nutrition"]
assert set(AREAS) == {"body", *ENTRY_AREAS}


def enterable(concepts: dict | None = None) -> dict[str, list[Concept]]:
    """{area: [concepts]} of everything that can be entered by hand, in the
    order of the page (body: scales, tape, caliper; otherwise by name).
    Laboratory values have their own page."""
    concepts = concepts if concepts is not None else catalogue()
    found = {area: [] for area in AREAS}
    for concept in concepts.values():
        area = area_of(concept)
        if (
            concept.kind != "quantity"
            or concept.code in NOT_HERE
            or area not in found
            or "lab" in (concept.domains or [])
            or concept.code.startswith("kindly:sleepdiary.")
        ):  # the sleep diary has its own page (ADR-0068)
            continue
        found[area].append(concept)
    body_order = [*SCALES, *TAPE, *CALIPER]
    for area, items in found.items():
        items.sort(
            key=(lambda c: body_order.index(c.code) if c.code in body_order else 99)
            if area == "body"
            else (lambda c: (FIRST.index(c.code) if c.code in FIRST else 99, str(c.name).lower()))
        )
    return found


def from_source(subject_id, code: str, days: int = 30) -> str:
    """The data source that recorded this value for the person in the last ``days`` days ("" when none, or only
    the person's own entries): such a value is not offered for entering by hand (request, 2026-12-17."""
    from datetime import timedelta

    from django.utils import timezone

    from .manual import SOURCE
    from .models import Observation

    since = timezone.localdate() - timedelta(days=days)
    found = (
        Observation.objects.filter(subject_id=subject_id, concept_id=code, day__gte=since)
        .exclude(source=SOURCE)
        .values_list("source", flat=True)
        .first()
    )
    return found or ""


def summary(items, count=4) -> str:
    """A few names of an area's values, without repeating one."""
    names = []
    for concept in items:
        name = str(concept.name).split(" (")[0]
        if name not in names:
            names.append(name)
    return ", ".join(names[:count])


def caliper_sites(formula: str) -> tuple:
    """The skinfolds to enter: the three of the chosen equations, or all
    five when none is chosen."""
    if formula in CALIPER_SITES:
        return tuple(f"kindly:skinfold.{site}" for site in CALIPER_SITES[formula])
    return CALIPER


def latest_height(subject_id) -> float | None:
    row = (
        Observation.objects.filter(subject_id=subject_id, concept_id=HEIGHT)
        .order_by("-day", "-start")
        .values_list("value", flat=True)
        .first()
    )
    return row


def body_context(user, day: date) -> dict:
    """What the calculations need from the profile, at the day of the entry."""
    return {
        "height": latest_height(user.subject_id),
        "formula": user.body_formula or "",
        "age": day.year - user.birth_year if user.birth_year else None,
    }


def missing(context: dict, what: str) -> list[str]:
    """What the profile lacks for a calculation ("tape" or "caliper")."""
    lacking = []
    if what == "tape" and not context.get("height"):
        lacking.append(_("your height"))
    if not context.get("formula"):
        lacking.append(_("the equations for men or women"))
    if what == "caliper" and not context.get("age"):
        lacking.append(_("your year of birth"))
    return lacking


def save(request, area: str, values: dict, moment: datetime, *, warn: bool = True, via: str = "") -> RawRecord:
    """Store own values of one area ({code: value in the catalogue's unit})
    and translate them at once. ``via="assistant"``: the assistant proposed
    it and the person confirmed (shown with the AI mark, health/marks.py)."""
    tz = timezone.get_current_timezone_name()
    payload = {"values": values, "measured_at": moment.isoformat(timespec="minutes"), "tz": tz}
    if via:
        payload["via"] = via
    if area == "body":
        payload["context"] = body_context(request.user, moment.date())
    now = timezone.now()
    with transaction.atomic(using=DATABASE):
        record = RawRecord.objects.create(
            subject_id=request.user.subject_id,
            source=SOURCE,
            external_account_id=ACCOUNT,
            data_type=entry_type(area),
            source_key=str(uuid.uuid4()),
            payload=payload,
            payload_sha256=payload_hash(payload),
            occurred_at=timezone.make_aware(moment, timezone.get_current_timezone()),
            occurred_tz=tz,
            first_seen_at=now,
            last_seen_at=now,
        )
        map_pending(RawRecord.objects.filter(pk=record.pk))
    if warn:
        deviations(request, moment.date(), values)
    return record


def calculated(record: RawRecord) -> list[str]:
    """The values kindly calculated from an entry, readable."""
    from .units import shown_unit
    from .views import fmt

    concepts = Concept.objects.in_bulk([WAIST_HEIGHT, FAT_NAVY, FAT_SKINFOLD])
    return [
        f"{concepts[o.concept_id].name}: {fmt(o.value, concepts[o.concept_id])} "
        f"{shown_unit(concepts[o.concept_id].unit, o.concept_id)}".strip()
        for o in Observation.objects.filter(raw_record=record, concept_id__in=list(concepts))
    ]


def saved_message(request, record: RawRecord) -> None:
    found = calculated(record)  # no count of days after saving (ADR-0110)
    if found:
        text = _("Saved. Calculated: %(values)s.") % {"values": "; ".join(found)}
    else:
        text = _("Saved.")
    messages.success(request, text)


def deviations(request, day, values: dict) -> None:
    """Point out an own value far from another source's value of the same
    day; it is stored and used all the same (the person decides)."""
    from .views import fmt, source_label

    concepts = Concept.objects.in_bulk(list(values))
    others = (
        Observation.objects.filter(subject_id=request.user.subject_id, day=day, concept_id__in=list(values))
        .exclude(source=SOURCE)
        .values_list("concept_id", "source", "value")
    )
    for code, source, other in others:
        own = values[code]
        if other and abs(own - other) > DEVIATION * abs(other):
            concept = concepts[code]
            messages.warning(
                request,
                _(
                    "Your %(name)s (%(own)s) differs strongly from the value of %(source)s on the same day (%(other)s). "
                    "Your entry counts first; please check it if it was not meant that way."
                )
                % {
                    "name": concept.name,
                    "own": fmt(own, concept),
                    "source": source_label(source),
                    "other": fmt(other, concept),
                },
            )


def entries(subject_id):
    """The person's own entries (not the laboratory values)."""
    types = [MEASUREMENT] + [entry_type(a) for a in ENTRY_AREAS]
    return RawRecord.objects.filter(subject_id=subject_id, source=SOURCE, data_type__in=types, deleted_at__isnull=True)
