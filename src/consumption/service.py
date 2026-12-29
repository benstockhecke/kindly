"""
Drinks (Zielgruppen Z2, ADR-0124): the day's entry and what the page shows. Calm, without moral: no rating of
an amount, no streak, no counter; a quiet hint about counselling only when a week was very heavy.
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

from .mappers import DATA_TYPE, GLASSES, GRAMS, MAX_GLASSES, STANDARD_DRINK

FDDB = "kindly:nutrition.alcohol"  # from the food diary, where the person notes drinks there (Z2: taken over)
SLEEP, HRV, RESTING = "loinc:93832-4", "kindly:hrv.night_rmssd", "loinc:40443-4"
# A week with more than this on average a day gets the quiet hint about counselling (Z2). 40 g is about two
# litres of beer; the German guidance for low-risk drinking is far below (DHS: at most 12 g for women, 24 g for
# men, with days without). kindly does not rate: it only says where to talk if one wants to.
HEAVY_WEEK_GRAMS = 7 * 40


def _records(subject_id):
    return RawRecord.objects.filter(subject_id=subject_id, source=SOURCE, data_type=DATA_TYPE)


def entry(subject_id, day: date) -> dict:
    record = _records(subject_id).filter(source_key=f"drinks-{day.isoformat()}").first()
    return dict(record.payload) if record else {}


def save_entry(subject_id, day: date, counts: dict, none: bool = False) -> None:
    """One entry per day; saving again replaces it (raw records are not changed, ADR-0007)."""
    payload = {"day": day.isoformat()}
    if none:
        payload["none"] = True
    else:
        payload.update({k: int(v) for k, v in counts.items() if k in GLASSES and v and 0 < int(v) <= MAX_GLASSES})
    key = f"drinks-{day.isoformat()}"
    now = timezone.now()
    with transaction.atomic(using=DATABASE):
        _records(subject_id).filter(source_key=key).delete()
        if len(payload) == 1:
            return
        record = RawRecord.objects.create(
            subject_id=subject_id,
            source=SOURCE,
            external_account_id=ACCOUNT,
            data_type=DATA_TYPE,
            source_key=key,
            payload=payload,
            payload_sha256=payload_hash(payload),
            occurred_at=timezone.make_aware(datetime.combine(day, time(20, 0))),
            occurred_tz=timezone.get_current_timezone_name(),
            first_seen_at=now,
            last_seen_at=now,
        )
        map_pending(RawRecord.objects.filter(pk=record.pk))


def _daily(subject_id, code: str, start: date, end: date) -> dict:
    from goals.service import daily

    return daily(subject_id, code, start, end)


def course(subject_id, today: date, days: int = 14) -> dict:
    """The last days: grams (own entry, else the food diary's alcohol), and the night after next to it."""
    start = today - timedelta(days=days - 1)
    own = _daily(subject_id, GRAMS, start, today)
    fddb = _daily(subject_id, FDDB, start, today)
    sleep = _daily(subject_id, SLEEP, start, today + timedelta(days=1))
    hrv = _daily(subject_id, HRV, start, today + timedelta(days=1))
    resting = _daily(subject_id, RESTING, start, today + timedelta(days=1))
    rows = []
    for i in range(days):
        day = today - timedelta(days=i)
        grams = own.get(day, fddb.get(day))
        night = day + timedelta(days=1)  # a night's values belong to the day of waking up
        rows.append(
            {
                "day": day,
                "grams": grams,
                "drinks": None if grams is None else round(grams / STANDARD_DRINK, 1),
                "from_fddb": day not in own and day in fddb,
                "sleep": sleep.get(night),
                "hrv": hrv.get(night),
                "resting": resting.get(night),
            }
        )
    weeks = []
    for w in range(4):
        last = today - timedelta(days=7 * w)
        first = last - timedelta(days=6)
        week_own = _daily(subject_id, GRAMS, first, last)
        week_fddb = _daily(subject_id, FDDB, first, last)
        known = {d: week_own.get(d, week_fddb.get(d)) for d in set(week_own) | set(week_fddb)}
        weeks.append(
            {
                "first": first,
                "last": last,
                "grams": round(sum(known.values())) if known else None,
                "entered": len(known),
                "without": sum(1 for v in known.values() if v == 0),
            }
        )
    heavy = weeks[0]["grams"] is not None and weeks[0]["grams"] > HEAVY_WEEK_GRAMS
    return {"rows": rows, "weeks": weeks, "heavy": heavy}
