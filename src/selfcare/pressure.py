"""
Blood pressure at home (ADR-0068), as the German Hypertension League
(Deutsche Hochdruckliga) advises for a measuring week: seven days, in the
morning and in the evening two readings each; the first day is left out,
the average of the others counts.

The readings are own entries of the area "vital signs" (ADR-0039), so they
appear everywhere a blood pressure does. kindly shows the person's own
averages and, the same for everybody, what the guidelines say; it does not
judge her values (the medical-device question stays apart).
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, time, timedelta
from statistics import mean

from django.db import transaction
from django.utils import timezone

from core.routers import DATABASE
from health.manual import ACCOUNT, SOURCE, entry_type
from health.mapping import map_pending
from health.models import Observation
from sources.models import RawRecord
from sources.sync import payload_hash

SYSTOLIC, DIASTOLIC = "loinc:8480-6", "loinc:8462-4"
WEEK = 7
NOON = 12  # readings before noon count as morning
SLOT_TIME = {"morning": time(7, 30), "evening": time(20, 0)}


def save(subject_id, day: date, slot: str, readings: list[tuple[int, int]]) -> int:
    """Store one or two readings of a morning or an evening; returns how many."""
    tz = timezone.get_current_timezone()
    now = timezone.now()
    base = datetime.combine(day, SLOT_TIME.get(slot, time(12)))
    local = timezone.localtime()
    if day == local.date() and (local.hour < NOON) == (slot == "morning"):  # measured just now
        base = datetime.combine(day, local.time().replace(second=0, microsecond=0)) - timedelta(minutes=2)
    stored = []
    with transaction.atomic(using=DATABASE):
        for i, (systolic, diastolic) in enumerate(readings):
            moment = base + timedelta(minutes=2 * i)
            payload = {
                "values": {SYSTOLIC: systolic, DIASTOLIC: diastolic},
                "measured_at": moment.isoformat(timespec="minutes"),
                "tz": tz.key,
                "slot": slot,
            }
            stored.append(
                RawRecord.objects.create(
                    subject_id=subject_id,
                    source=SOURCE,
                    external_account_id=ACCOUNT,
                    data_type=entry_type("vitals"),
                    source_key=str(uuid.uuid4()),
                    payload=payload,
                    payload_sha256=payload_hash(payload),
                    occurred_at=timezone.make_aware(moment, tz),
                    occurred_tz=tz.key,
                    first_seen_at=now,
                    last_seen_at=now,
                )
            )
        map_pending(RawRecord.objects.filter(pk__in=[r.pk for r in stored]))
    return len(stored)


def readings(subject_id, start: date, end: date) -> list[dict]:
    """Each reading: day, morning or evening, systolic and diastolic."""
    rows = Observation.objects.filter(
        subject_id=subject_id, concept_id__in=(SYSTOLIC, DIASTOLIC), day__gte=start, day__lte=end
    ).values("raw_record_id", "concept_id", "value", "day", "start")
    by_record: dict = {}
    for r in rows:
        item = by_record.setdefault(r["raw_record_id"], {"day": r["day"], "start": r["start"]})
        item["sys" if r["concept_id"] == SYSTOLIC else "dia"] = r["value"]
    found = []
    for item in by_record.values():
        if "sys" not in item or "dia" not in item:
            continue
        local = timezone.localtime(item["start"]) if item["start"] else None
        item["slot"] = "morning" if local is None or local.hour < NOON else "evening"
        item["time"] = local.time() if local else None
        found.append(item)
    return sorted(found, key=lambda r: (r["day"], r["time"] or time(0)))


def _average(items) -> dict | None:
    if not items:
        return None
    return {"sys": round(mean(r["sys"] for r in items)), "dia": round(mean(r["dia"] for r in items)), "n": len(items)}


def week(subject_id, today: date) -> dict:
    """The last seven days, morning and evening, and the average as the
    league counts it (without the first day of the week, once there are
    more days)."""
    start = today - timedelta(days=WEEK - 1)
    found = readings(subject_id, start, today)
    days = []
    for i in range(WEEK):
        day = start + timedelta(days=i)
        of_day = [r for r in found if r["day"] == day]
        days.append(
            {
                "day": day,
                "morning": _average([r for r in of_day if r["slot"] == "morning"]),
                "evening": _average([r for r in of_day if r["slot"] == "evening"]),
            }
        )
    measured = sorted({r["day"] for r in found})
    counted = [r for r in found if not measured or r["day"] != measured[0]] if len(measured) >= 4 else found
    return {
        "days": days,
        "average": _average(counted),
        "measured_days": len(measured),
        "left_out": measured[0] if len(measured) >= 4 else None,
        "morning": _average([r for r in counted if r["slot"] == "morning"]),
        "evening": _average([r for r in counted if r["slot"] == "evening"]),
    }


def weeks(subject_id, today: date, count: int = 12) -> list[dict]:
    """The average of each of the last weeks with readings, newest first."""
    start = today - timedelta(days=7 * count - 1)
    found = readings(subject_id, start, today)
    rows = []
    for i in range(count):
        end = today - timedelta(days=7 * i)
        begin = end - timedelta(days=6)
        average = _average([r for r in found if begin <= r["day"] <= end])
        if average:
            rows.append({"start": begin, "end": end, **average})
    return rows
