"""
Smoke-free (Zielgruppen Z8, ADR-0130): the stop date, cravings in a short entry, how resting heart rate, HRV and
sleep develop since. No counter of money saved, no pressure: one calm sentence about the course.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from statistics import mean

from django.db import transaction
from django.utils import timezone

from core.routers import DATABASE
from health.manual import ACCOUNT, SOURCE
from health.mapping import map_pending
from sources.models import RawRecord
from sources.sync import payload_hash

from .mappers import CIGARETTES, CRAVING, SMOKING_TYPE, STOP

SLEEP, HRV, RESTING = "loinc:93832-4", "kindly:hrv.night_rmssd", "loinc:40443-4"
BEFORE_DAYS = 28


def _records(subject_id):
    return RawRecord.objects.filter(subject_id=subject_id, source=SOURCE, data_type=SMOKING_TYPE)


def entry(subject_id, day: date) -> dict:
    record = _records(subject_id).filter(source_key=f"smoking-{day.isoformat()}").first()
    return dict(record.payload) if record else {}


def save_entry(subject_id, day: date, **changes) -> None:
    """The day's entry, merged with what was there (one record per day, replaced: ADR-0007)."""
    payload = {
        k: v
        for k, v in {**entry(subject_id, day), **changes, "day": day.isoformat()}.items()
        if v not in (None, "", False)
    }
    key = f"smoking-{day.isoformat()}"
    now = timezone.now()
    with transaction.atomic(using=DATABASE):
        _records(subject_id).filter(source_key=key).delete()
        if len(payload) == 1:
            return
        record = RawRecord.objects.create(
            subject_id=subject_id,
            source=SOURCE,
            external_account_id=ACCOUNT,
            data_type=SMOKING_TYPE,
            source_key=key,
            payload=payload,
            payload_sha256=payload_hash(payload),
            occurred_at=timezone.make_aware(datetime.combine(day, time(12, 0))),
            occurred_tz=timezone.get_current_timezone_name(),
            first_seen_at=now,
            last_seen_at=now,
        )
        map_pending(RawRecord.objects.filter(pk=record.pk))


def stop_date(subject_id) -> date | None:
    from health.models import Observation

    return (
        Observation.objects.filter(subject_id=subject_id, concept_id=STOP)
        .order_by("-day")
        .values_list("day", flat=True)
        .first()
    )


def _daily(subject_id, code, start, end) -> dict:
    from goals.service import daily

    return daily(subject_id, code, start, end)


def since_stop(subject_id, today: date) -> dict:
    """Before (the four weeks before the stop) and since, for resting heart rate, HRV and sleep; the cravings of
    the last two weeks."""
    stop = stop_date(subject_id)
    result = {
        "stop": stop,
        "days": (today - stop).days if stop else None,
        "values": [],
        "cravings": _daily(subject_id, CRAVING, today - timedelta(days=13), today),
        "cigarettes": _daily(subject_id, CIGARETTES, today - timedelta(days=13), today),
    }
    if not stop:
        return result
    for code in (RESTING, HRV, SLEEP):
        before = _daily(subject_id, code, stop - timedelta(days=BEFORE_DAYS), stop - timedelta(days=1))
        since = _daily(subject_id, code, stop, today)
        if before and since:
            result["values"].append(
                {
                    "code": code,
                    "before": mean(before.values()),
                    "since": mean(since.values()),
                    "n_before": len(before),
                    "n_since": len(since),
                }
            )
    return result
