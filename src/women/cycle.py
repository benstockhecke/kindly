"""
The cycle from the bleeding entries (ADR-0053). A period starts on a day
with at least light bleeding after at least two days without; its length
runs while there is any bleeding. Cycle length: from one start to the next.
The next period is estimated from the median of the last six cycles, with
their spread. Explicitly no fertile window for contraception: such an app
would be a medical device, and calendar methods are unreliable.
"""

from __future__ import annotations

from datetime import date, timedelta
from statistics import median

from health.models import Observation

BLEEDING = "kindly:women.bleeding"
START_LEVEL = 2  # light
GAP = 2


def starts(subject_id, since: date) -> list[dict]:
    days = dict(
        Observation.objects.filter(subject_id=subject_id, concept_id=BLEEDING, day__gte=since).values_list(
            "day", "value"
        )
    )
    periods, last_bleeding, last_period_day = [], None, None
    for day in sorted(days):
        level = days[day]
        if level >= START_LEVEL and (last_period_day is None or (day - last_period_day).days > GAP):
            periods.append({"start": day, "length": 1})  # spotting before does not delay the start
        elif (
            level >= 1
            and periods
            and (day - periods[-1]["start"]).days < 12
            and last_bleeding
            and (day - last_bleeding).days <= GAP
        ):
            periods[-1]["length"] = (day - periods[-1]["start"]).days + 1
        if level >= 1:
            last_bleeding = day
        if level >= START_LEVEL:
            last_period_day = day
    return periods


def summary(subject_id, today: date) -> dict:
    periods = starts(subject_id, today - timedelta(days=400))
    lengths = [(b["start"] - a["start"]).days for a, b in zip(periods, periods[1:])][-6:]
    result = {"periods": periods[-6:], "lengths": lengths, "last": periods[-1] if periods else None}
    if periods:
        result["day_of_cycle"] = (today - periods[-1]["start"]).days + 1
    if len(lengths) >= 2:
        typical = round(median(lengths))
        result.update(
            {
                "typical": typical,
                "shortest": min(lengths),
                "longest": max(lengths),
                "next": periods[-1]["start"] + timedelta(days=typical),
                "next_from": periods[-1]["start"] + timedelta(days=min(lengths)),
                "next_to": periods[-1]["start"] + timedelta(days=max(lengths)),
                "period_days": round(median(p["length"] for p in periods[-6:])),
            }
        )
    return result
