"""
Training load over weeks (ADR-0055), after the impulse-response model of
Banister as sports apps use it:

* daily load: Garmin's training load of the day's trainings where there is
  one, else the minutes of training (a coarse stand-in: an hour of walking
  counts like an hour of intervals);
* fitness (chronic load, CTL): exponentially weighted mean over 42 days;
* fatigue (acute load, ATL): the same over 7 days;
* form (TSB): fitness minus fatigue. Clearly negative after hard weeks,
  positive when rested.

Trainings are linked across sources (ADR-0016), so one training counts once:
per day the source with the most load is taken.
"""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import date, timedelta

from .models import Observation

LOAD, DURATION = "kindly:training.load", "kindly:training.duration"
CTL_DAYS, ATL_DAYS = 42, 7
HISTORY = 180


def daily_load(subject_id, start: date, end: date) -> tuple[dict, str]:
    rows = Observation.objects.filter(
        subject_id=subject_id, concept_id__in=[LOAD, DURATION], day__gte=start, day__lte=end
    ).values("concept_id", "day", "value", "source")
    sums = defaultdict(lambda: defaultdict(float))
    for r in rows:
        sums[(r["concept_id"], r["day"])][r["source"]] += r["value"]
    has_load = any(c == LOAD for c, _d in sums)
    code = LOAD if has_load else DURATION
    return {d: max(by_source.values()) for (c, d), by_source in sums.items() if c == code}, code


def series(subject_id, today: date, days: int = 90) -> dict | None:
    start = today - timedelta(days=HISTORY)
    load, code = daily_load(subject_id, start, today)
    if not load:
        return None
    ctl = atl = 0.0
    k_ctl, k_atl = 1 - math.exp(-1 / CTL_DAYS), 1 - math.exp(-1 / ATL_DAYS)
    points = []
    day = start
    while day <= today:
        value = load.get(day, 0.0)
        ctl += (value - ctl) * k_ctl
        atl += (value - atl) * k_atl
        if day > today - timedelta(days=days):
            points.append((day, ctl, atl))
        day += timedelta(days=1)
    return {
        "points": points,
        "ctl": round(ctl, 1),
        "atl": round(atl, 1),
        "tsb": round(ctl - atl, 1),
        "by_minutes": code == DURATION,
        "days_with_load": sum(1 for v in load.values() if v > 0),
    }


def svg(points, width: int = 600, height: int = 120) -> dict:
    """Polylines for fitness and fatigue, server-drawn (no inline styles)."""
    if len(points) < 2:
        return {}
    top = max(max(c, a) for _d, c, a in points) or 1
    step = width / (len(points) - 1)

    def line(index):
        return " ".join(
            f"{i * step:.1f},{height - p[index] / top * (height - 6) - 3:.1f}" for i, p in enumerate(points)
        )

    return {"ctl": line(1), "atl": line(2), "width": width, "height": height}
