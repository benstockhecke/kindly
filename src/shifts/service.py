"""Shift work (Zielgruppen Z9, ADR-0131): the plan, from a rotation or the calendar, and the values per shift."""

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

from .mappers import BY_NUMBER, DATA_TYPE, KIND, LETTERS, SHIFTS, WORDS

SLEEP, SUNSHINE = "loinc:93832-4", "kindly:weather.sunshine"
MAX_ROTATION_DAYS = 120


def _records(subject_id):
    return RawRecord.objects.filter(subject_id=subject_id, source=SOURCE, data_type=DATA_TYPE)


def set_shift(subject_id, day: date, shift: str) -> None:
    """One record per day, replaced (ADR-0007); "" removes the day's shift."""
    key = f"shift-{day.isoformat()}"
    now = timezone.now()
    with transaction.atomic(using=DATABASE):
        _records(subject_id).filter(source_key=key).delete()
        if shift not in SHIFTS:
            return
        payload = {"day": day.isoformat(), "shift": shift}
        record = RawRecord.objects.create(
            subject_id=subject_id,
            source=SOURCE,
            external_account_id=ACCOUNT,
            data_type=DATA_TYPE,
            source_key=key,
            payload=payload,
            payload_sha256=payload_hash(payload),
            occurred_at=timezone.make_aware(datetime.combine(day, time(12, 0))),
            occurred_tz=timezone.get_current_timezone_name(),
            first_seen_at=now,
            last_seen_at=now,
        )
        map_pending(RawRecord.objects.filter(pk=record.pk))


def rotation(subject_id, start: date, pattern: str, days: int) -> int:
    """Fill the days from ``start`` with a repeating rotation, e.g. "FFSSNN--"; returns the days set."""
    steps = [LETTERS[c] for c in pattern.upper() if c in LETTERS]
    if not steps:
        return 0
    days = max(1, min(MAX_ROTATION_DAYS, days))
    for i in range(days):
        set_shift(subject_id, start + timedelta(days=i), steps[i % len(steps)])
    return days


def plan(subject_id, first: date, last: date) -> dict:
    """{day: shift key} of the own entries."""
    return {
        date.fromisoformat(r.payload["day"]): r.payload.get("shift")
        for r in _records(subject_id).filter(
            source_key__gte=f"shift-{first.isoformat()}", source_key__lte=f"shift-{last.isoformat()}"
        )
    }


RECENT_DAYS = 28


def circumstances(subject_id, today: date) -> tuple[str, ...]:
    """For core.circumstances (ADR-0179): night shifts or changing shifts in the last four weeks or the coming
    one. Always the same shift is a regular day like any other."""
    from core.circumstances import SHIFTS as KEY

    worked = set(plan(subject_id, today - timedelta(days=RECENT_DAYS), today + timedelta(days=7)).values())
    worked -= {"off", None}
    return (KEY,) if "night" in worked or len(worked) > 1 else ()


def from_calendar(subject_id, first: date, last: date) -> dict:
    """{day: shift key} read from the titles of the connected calendars (e.g. "Frühdienst", "Nachtschicht")."""
    from planner.external import appointments, per_day

    found = {}
    for day, items in per_day(appointments(subject_id, first, last), first, last).items():
        for a in items:
            title = (a.get("title") or "").lower()
            for shift, words in WORDS:
                if any(w in title for w in words):
                    found.setdefault(day, shift)
                    break
    return found


def per_shift(subject_id, today: date, days: int = 120) -> list[dict]:
    """Sleep and sunshine (weather, as context for daylight) per kind of shift, as the person's own means."""
    from goals.service import daily

    start = today - timedelta(days=days)
    kinds = daily(subject_id, KIND, start, today)
    sleep, sun = daily(subject_id, SLEEP, start, today + timedelta(days=1)), daily(subject_id, SUNSHINE, start, today)
    rows = []
    for key, (number, label) in SHIFTS.items():
        shift_days = [d for d, v in kinds.items() if int(v) == number]
        if not shift_days:
            continue
        # the sleep after the shift: the night that ends on the next day (a night's value belongs to the day of waking)
        after = [sleep[d + timedelta(days=1)] for d in shift_days if d + timedelta(days=1) in sleep]
        light = [sun[d] for d in shift_days if d in sun]
        rows.append(
            {
                "key": key,
                "label": label,
                "days": len(shift_days),
                "sleep": mean(after) if after else None,
                "sunshine": mean(light) if light else None,
            }
        )
    return rows


def label_of(number) -> str:
    key = BY_NUMBER.get(int(number))
    return SHIFTS[key][1] if key else ""
