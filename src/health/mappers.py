"""
The mappers of kindly's own entries (ADR-0015): laboratory values and the
quick entry. The mappers of the sources live in their modules
(sources/<source>/mappers.py, ADR-0030).

Raise the version of a mapper whenever what it produces changes; the
housekeeping job then translates its records again.

Not copied, on purpose: titles, notes and descriptions (free text), names,
profile pictures and GPS positions (Garmin activities carry all of these).
"""

from __future__ import annotations

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from .manual import ENTRY_AREAS, LAB_RESULT, MEASUREMENT, MEASUREMENT_CONCEPTS, entry_type
from .manual import SOURCE as KINDLY
from .mapping import Obs, Result, mapper, number
from .models import Provenance


@mapper(KINDLY, LAB_RESULT, 1)
def lab_result(payload, record):
    """{"concept", "value", "unit", "sampled_at" (local, ISO), "tz", "reference_low",
    "reference_high", "lab"} as written by the laboratory entry page."""
    from .models import Concept

    tz_name = payload.get("tz") or "Europe/Berlin"
    try:
        local = datetime.fromisoformat(payload.get("sampled_at") or "")
        zone = ZoneInfo(tz_name)
    except (ValueError, KeyError):
        return Result(Provenance.LAB)
    start = (local if local.tzinfo else local.replace(tzinfo=zone)).astimezone(UTC)
    concept = Concept.objects.filter(code=payload.get("concept")).first()
    if concept is None:
        return Result(Provenance.LAB)
    unit = payload.get("unit") or concept.unit
    detail = {}
    for field in ("reference_low", "reference_high"):
        bound = number(payload.get(field))
        if bound is not None:
            try:
                detail[field] = concept.to_canonical(bound, unit)
            except KeyError:
                pass
    if payload.get("lab"):
        detail["lab"] = str(payload["lab"])[:100]
    return Result(
        Provenance.LAB,
        observations=[
            Obs(concept.code, payload.get("value"), local.date(), unit=unit, start=start, tz=tz_name, detail=detail),
        ],
    )


def _local(payload):
    """The local moment of an entry and its zone, or None."""
    tz_name = payload.get("tz") or "Europe/Berlin"
    try:
        local = datetime.fromisoformat(payload.get("measured_at") or "")
        zone = ZoneInfo(tz_name)
    except (ValueError, KeyError):
        return None
    return local, (local if local.tzinfo else local.replace(tzinfo=zone)).astimezone(UTC), tz_name


def _entry_concept(code, area):
    """A quantity of the catalogue that may be entered for this area (not a
    laboratory value, not one kindly calculates)."""
    from .manual import CALCULATED
    from .models import Concept
    from .priority import area_of

    concept = Concept.objects.filter(code=code, kind="quantity").first()
    if concept is None or code in CALCULATED or "lab" in (concept.domains or []) or area_of(concept) != area:
        return None
    return concept


@mapper(KINDLY, MEASUREMENT, 3)
def measurement(payload, record):
    """A body measurement (ADR-0039, ADR-0040): {"measured_at" (local, ISO),
    "tz", "values": {code: value in the catalogue's unit}, "context":
    {"height", "formula", "age"}} with what the profile said at the time of
    the entry. From it: the waist-to-height ratio, the body fat by the Navy
    equation (waist, neck, for women the hip) and by Jackson-Pollock (three
    skinfolds). Older forms: {"concept", "value", ...} of the quick entry;
    {"values", "navy"} where "navy" chose the equation (ADR-0039)."""
    from .body import navy_body_fat, skinfold_body_fat, waist_height
    from .manual import FAT_NAVY, FAT_SKINFOLD, HEIGHT, HIP, NECK, WAIST, WAIST_HEIGHT

    moment = _local(payload)
    if moment is None:
        return Result(Provenance.SELF)
    local, start, tz_name = moment
    if "values" not in payload:  # the quick entry before ADR-0040
        if payload.get("concept") not in MEASUREMENT_CONCEPTS:
            return Result(Provenance.SELF)
        return Result(
            Provenance.SELF,
            observations=[
                Obs(
                    payload["concept"],
                    payload.get("value"),
                    local.date(),
                    unit=payload.get("unit") or "",
                    start=start,
                    tz=tz_name,
                )
            ],
        )
    values = {}
    for code, value in (payload.get("values") or {}).items():
        if _entry_concept(code, "body") is not None and number(value) is not None:
            values[code] = number(value)
    context = payload.get("context") or {}
    height = values.get(HEIGHT) or number(context.get("height"))
    formula = payload["navy"] if "navy" in payload else (context.get("formula") or "")
    observations = [Obs(code, value, local.date(), start=start, tz=tz_name) for code, value in values.items()]
    ratio = waist_height(values.get(WAIST), height)
    if ratio is not None:
        observations.append(Obs(WAIST_HEIGHT, ratio, local.date(), start=start, tz=tz_name))
    fat = navy_body_fat(
        formula, height_cm=height, waist_cm=values.get(WAIST), neck_cm=values.get(NECK), hip_cm=values.get(HIP)
    )
    if fat is not None:
        observations.append(
            Obs(FAT_NAVY, fat, local.date(), start=start, tz=tz_name, detail={"formula": f"navy-{formula}"})
        )
    folds = {
        code.removeprefix("kindly:skinfold."): value
        for code, value in values.items()
        if code.startswith("kindly:skinfold.")
    }
    age = number(context.get("age"))
    fat = skinfold_body_fat(context.get("formula") or "", age=int(age) if age else None, folds=folds)
    if fat is not None:
        observations.append(
            Obs(
                FAT_SKINFOLD,
                fat,
                local.date(),
                start=start,
                tz=tz_name,
                detail={"formula": f"jackson-pollock-3-{context['formula']}"},
            )
        )
    return Result(Provenance.SELF, observations=observations)


def _own_entry(area):
    def own_entry(payload, record):
        """Values entered by hand (ADR-0039, ADR-0040): {"values": {code:
        value}, "measured_at" (local, ISO), "tz"}, or one value {"concept",
        "value", "unit", ...}; only values of this area."""
        moment = _local(payload)
        if moment is None:
            return Result(Provenance.SELF)
        local, start, tz_name = moment
        entered = payload.get("values") or (
            {payload.get("concept"): payload.get("value")} if payload.get("concept") else {}
        )
        observations = []
        for code, value in entered.items():
            if _entry_concept(code, area) is not None and number(value) is not None:
                observations.append(Obs(code, number(value), local.date(), start=start, tz=tz_name))
        return Result(Provenance.SELF, observations=observations)

    return own_entry


for _area in ENTRY_AREAS:
    mapper(KINDLY, entry_type(_area), 2)(_own_entry(_area))
