"""
Entries of a day (men's health) or of a night (sleep diary), ADR-0068: one
raw record per day and kind; saving again replaces it (raw records are not
changed, ADR-0007), as in women's health.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from django.db import transaction
from django.utils import timezone

from core.routers import DATABASE
from health.manual import ACCOUNT, SOURCE
from health.mapping import map_pending
from sources.models import RawRecord
from sources.sync import payload_hash

MEN, SLEEP = "men_day", "sleep_diary"
PREFIX = {MEN: "men", SLEEP: "sleepdiary"}


def _records(subject_id, data_type):
    return RawRecord.objects.filter(subject_id=subject_id, source=SOURCE, data_type=data_type, deleted_at__isnull=True)


def entry(subject_id, data_type: str, day: date) -> dict:
    record = _records(subject_id, data_type).filter(source_key=f"{PREFIX[data_type]}-{day.isoformat()}").first()
    return dict(record.payload) if record else {}


def entries(subject_id, data_type: str, start: date, end: date) -> dict:
    prefix = PREFIX[data_type]
    return {
        date.fromisoformat(r.payload["day"]): r.payload
        for r in _records(subject_id, data_type).filter(
            source_key__gte=f"{prefix}-{start.isoformat()}", source_key__lte=f"{prefix}-{end.isoformat()}"
        )
    }


def save(subject_id, data_type: str, day: date, payload: dict) -> None:
    payload = {"day": day.isoformat(), **{k: v for k, v in payload.items() if v not in (None, "", [])}}
    key = f"{PREFIX[data_type]}-{day.isoformat()}"
    now = timezone.now()
    with transaction.atomic(using=DATABASE):
        _records(subject_id, data_type).filter(source_key=key).delete()
        if len(payload) == 1:
            return
        record = RawRecord.objects.create(
            subject_id=subject_id,
            source=SOURCE,
            external_account_id=ACCOUNT,
            data_type=data_type,
            source_key=key,
            payload=payload,
            payload_sha256=payload_hash(payload),
            occurred_at=timezone.make_aware(datetime.combine(day, time(8 if data_type == SLEEP else 20, 0))),
            occurred_tz=timezone.get_current_timezone_name(),
            first_seen_at=now,
            last_seen_at=now,
        )
        map_pending(RawRecord.objects.filter(pk=record.pk))


def minutes(text: str | None) -> int | None:
    """ "23:15" -> minutes after midnight."""
    try:
        hours, mins = (text or "").split(":")
        return int(hours) * 60 + int(mins)
    except ValueError:
        return None


def night(payload: dict) -> dict | None:
    """The night of a sleep diary entry (the day is the day of waking up):
    time in bed, slept, efficiency. In bed from "bed" to "up"; asleep is that
    less the time to fall asleep, the time awake in the night and the time
    between waking up and getting up."""
    bed, up = minutes(payload.get("bed")), minutes(payload.get("up"))
    if bed is None or up is None:
        return None
    in_bed = (up - bed) % (24 * 60)
    if in_bed == 0:
        return None
    wake = minutes(payload.get("wake"))
    lying = (up - wake) % (24 * 60) if wake is not None and (up - wake) % (24 * 60) < in_bed else 0
    asleep = max(0, in_bed - (payload.get("latency") or 0) - (payload.get("awake") or 0) - lying)
    return {"in_bed": in_bed, "asleep": asleep, "efficiency": round(100 * asleep / in_bed)}


def recent_days(today: date, count: int) -> list[date]:
    return [today - timedelta(days=i) for i in range(count)]
