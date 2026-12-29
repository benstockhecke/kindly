"""
Glucose next to sleep, training and meals (Zielgruppen Z11, ADR-0133). Behind KINDLY_GLUCOSE: a secondary display
of sensor data can itself be a medical device, so the topic stays off until that is clarified by a lawyer.

Shown: the course per day (mean, lowest, highest), the time in the person's OWN target range (entered by them or
their doctor), sleep, training minutes and energy eaten on the same days. Never: advice on insulin, corrections,
warnings of low or high values, forecasts.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from django.db import transaction
from django.utils import timezone

from core.routers import DATABASE
from health.glucose import values
from health.manual import ACCOUNT, SOURCE
from health.mapping import Obs, Result, map_pending, mapper, number
from health.models import Provenance
from sources.models import RawRecord
from sources.sync import payload_hash

TARGET_TYPE = "glucose_target"
TARGET_LOW, TARGET_HIGH = "kindly:glucose.target_low", "kindly:glucose.target_high"
SOURCES = (("dexcom", "egvs"), ("libreview", "glucose"))
SLEEP, TRAINING, ENERGY = "loinc:93832-4", "kindly:training.duration", "kindly:nutrition.energy"


@mapper(SOURCE, TARGET_TYPE, 1)
def target(payload, record):
    try:
        day = date.fromisoformat(payload.get("day") or "")
    except ValueError:
        return Result(Provenance.SELF)
    low, high = number(payload.get("low")), number(payload.get("high"))
    if low is None or high is None or not 40 <= low < high <= 400:
        return Result(Provenance.SELF)
    return Result(Provenance.SELF, observations=[Obs(TARGET_LOW, low, day), Obs(TARGET_HIGH, high, day)])


def save_target(subject_id, low: float, high: float) -> None:
    day = timezone.localdate()
    key = f"glucose-target-{day.isoformat()}"
    payload = {"day": day.isoformat(), "low": low, "high": high}
    now = timezone.now()
    with transaction.atomic(using=DATABASE):
        RawRecord.objects.filter(subject_id=subject_id, source=SOURCE, data_type=TARGET_TYPE, source_key=key).delete()
        record = RawRecord.objects.create(
            subject_id=subject_id,
            source=SOURCE,
            external_account_id=ACCOUNT,
            data_type=TARGET_TYPE,
            source_key=key,
            payload=payload,
            payload_sha256=payload_hash(payload),
            occurred_at=timezone.make_aware(datetime.combine(day, time(12))),
            occurred_tz=timezone.get_current_timezone_name(),
            first_seen_at=now,
            last_seen_at=now,
        )
        map_pending(RawRecord.objects.filter(pk=record.pk))


def target_range(subject_id) -> tuple[float, float] | None:
    from health.models import Observation

    found = {}
    for code in (TARGET_LOW, TARGET_HIGH):
        found[code] = (
            Observation.objects.filter(subject_id=subject_id, concept_id=code)
            .order_by("-day", "-id")
            .values_list("value", flat=True)
            .first()
        )
    if found[TARGET_LOW] is None or found[TARGET_HIGH] is None:
        return None
    return found[TARGET_LOW], found[TARGET_HIGH]


def _day_values(subject_id, start: date, end: date) -> dict:
    """{day: [values]} from the raw records of the glucose sources (the last record of a day counts)."""
    found = {}
    for source, kind in SOURCES:
        for r in RawRecord.objects.filter(
            subject_id=subject_id,
            source=source,
            data_type=kind,
            deleted_at__isnull=True,
            source_key__gte=start.isoformat(),
            source_key__lte=end.isoformat(),
        ):
            try:
                day = date.fromisoformat(r.payload.get("day") or "")
            except ValueError:
                continue
            found[day] = values(r.payload)
    return found


def course(subject_id, today: date, days: int = 14) -> dict:
    from goals.service import daily

    start = today - timedelta(days=days - 1)
    per_day = _day_values(subject_id, start, today)
    goal = target_range(subject_id)
    sleep = daily(subject_id, SLEEP, start, today + timedelta(days=1))
    training = daily(subject_id, TRAINING, start, today)
    energy = daily(subject_id, ENERGY, start, today)
    rows = []
    for d in (today - timedelta(days=i) for i in range(days)):
        found = per_day.get(d) or []
        inside = round(100 * sum(1 for v in found if goal[0] <= v <= goal[1]) / len(found)) if found and goal else None
        rows.append(
            {
                "day": d,
                "mean": round(sum(found) / len(found)) if found else None,
                "low": min(found) if found else None,
                "high": max(found) if found else None,
                "inside": inside,
                "sleep": sleep.get(d + timedelta(days=1)),
                "training": training.get(d),
                "energy": energy.get(d),
            }
        )
    # only columns with at least one value: on a tablet the table stays in view (usability)
    shown = {k: any(r[k] is not None for r in rows) for k in ("sleep", "training", "energy")}
    return {"rows": rows, "target": goal, "shown": shown}


def report_part(subject_id, start: date, end: date) -> dict | None:
    found = course(subject_id, end, (end - start).days + 1)
    return found if any(r["mean"] is not None for r in found["rows"]) else None
