"""
Dividing one's energy (Zielgruppen Z7, ADR-0129).

* Daily strain: steps and the minutes above the person's own heart rate limit (from the heart rate across the
  day of the watch, Garmin "heart_rate"), next to energy and mood from the diary.
* The limit comes from the person or their doctor, never from kindly. It is an own entry
  (``kindly:energy.hr_limit``), so its changes stay visible.
* The days after big strain: described as they were.
* Only behind KINDLY_PACING_HINTS (off): "perhaps less today" after a day of big strain.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from statistics import mean, median

LIMIT = "kindly:energy.hr_limit"
STEPS, ENERGY, MOOD = "loinc:41950-7", "kindly:mind.energy", "kindly:mind.mood"
GAP_MS = 5 * 60 * 1000  # longer gaps between pulse values count as nothing (watch off)
BIG = 0.75  # a day of big strain: steps in the top quarter of the last 60 days


def _daily(subject_id, code, start, end) -> dict:
    from goals.service import daily

    return daily(subject_id, code, start, end)


def circumstances(subject_id, today: date) -> tuple[str, ...]:
    """For core.circumstances (ADR-0179): the person divides their energy when the module is on. For them more
    movement can do harm (worse after exertion), so no general suggestion asks for it."""
    from core import profile
    from core.circumstances import PACING

    return (PACING,) if "energy" in (profile.load(subject_id).modules or []) else ()


def limit(subject_id) -> int | None:
    from health.models import Observation

    value = (
        Observation.objects.filter(subject_id=subject_id, concept_id=LIMIT)
        .order_by("-day", "-id")
        .values_list("value", flat=True)
        .first()
    )
    return int(value) if value is not None else None


def save_limit(request, value: int) -> None:
    from django.utils import timezone

    from health.own import save

    save(
        request,
        "vitals",
        {LIMIT: value},
        datetime.combine(timezone.localdate(), timezone.localtime().time()),
        warn=False,
    )


def minutes_above(subject_id, start: date, end: date, hr_limit: int | None) -> dict:
    """Per day the minutes with a pulse above the limit, from the watch's heart rate across the day."""
    if not hr_limit:
        return {}
    from sources.models import RawRecord

    found = {}
    for r in RawRecord.objects.filter(
        subject_id=subject_id, source="garmin", data_type="heart_rate", deleted_at__isnull=True
    ):
        try:
            day = date.fromisoformat(r.payload.get("calendarDate") or "")
        except ValueError:
            continue
        if not start <= day <= end:
            continue
        values = [v for v in (r.payload.get("heartRateValues") or []) if isinstance(v, list) and len(v) == 2]
        total = 0
        for (t, bpm), (t2, _b) in zip(values, values[1:]):
            if (
                isinstance(bpm, (int, float))
                and bpm > hr_limit
                and isinstance(t, (int, float))
                and isinstance(t2, (int, float))
            ):
                total += min(max(t2 - t, 0), GAP_MS)
        found[day] = round(total / 60000)
    return found


def course(subject_id, today: date, days: int = 14) -> dict:
    start = today - timedelta(days=days - 1)
    hr_limit = limit(subject_id)
    steps, energy, mood = (_daily(subject_id, c, start, today) for c in (STEPS, ENERGY, MOOD))
    above = minutes_above(subject_id, start, today, hr_limit)
    rows = [
        {"day": d, "steps": steps.get(d), "above": above.get(d), "energy": energy.get(d), "mood": mood.get(d)}
        for d in (today - timedelta(days=i) for i in range(days))
    ]
    return {"rows": rows, "limit": hr_limit, "after": after_big(subject_id, today)}


def _big(value, steps: dict) -> bool:
    """A day of big strain: in the top quarter of the days and above the middle (not when most days are alike)."""
    ordered = sorted(steps.values())
    return value >= ordered[int(len(ordered) * BIG)] and value > median(ordered)


def after_big(subject_id, today: date, days: int = 60) -> list[dict]:
    """The days after big strain (steps in the top quarter), with energy on the next two days against the usual."""
    start = today - timedelta(days=days)
    steps = _daily(subject_id, STEPS, start, today)
    energy = _daily(subject_id, ENERGY, start, today)
    if len(steps) < 14 or len(energy) < 7:
        return []
    usual = mean(energy.values())
    found = []
    for d in sorted((d for d, v in steps.items() if _big(v, steps)), reverse=True)[:6]:
        next1, next2 = energy.get(d + timedelta(days=1)), energy.get(d + timedelta(days=2))
        if next1 is None and next2 is None:
            continue
        found.append({"day": d, "steps": steps[d], "next1": next1, "next2": next2, "usual": usual})
    return found


def hint(subject_id, today: date) -> bool:
    """Behind KINDLY_PACING_HINTS (off): yesterday was a day of big strain and, after such days, the energy was
    lower before. Only then "perhaps less today"."""
    from core.medical import allowed

    if not allowed("pacing", subject_id):  # a medical part (ADR-0145)
        return False
    found = after_big(subject_id, today)
    yesterday = today - timedelta(days=1)
    if not any(f["day"] == yesterday for f in found):
        steps = _daily(subject_id, STEPS, today - timedelta(days=60), today)
        if steps.get(yesterday) is None or not _big(steps[yesterday], steps):
            return False
    lower = [f for f in found if f["day"] != yesterday and f["next1"] is not None and f["next1"] < f["usual"]]
    return len(lower) >= 2


def report_part(subject_id, start: date, end: date) -> dict | None:
    found = course(subject_id, end, (end - start).days + 1)
    return found if any(r["steps"] is not None or r["energy"] is not None for r in found["rows"]) else None
