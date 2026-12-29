"""
Energy burned, estimated from the food diary and the weight (ADR-0039).

Over weeks, what is eaten minus what is burned shows up in the weight
(the intake-balance method; validated against doubly labelled water, e.g.
Hall et al. 2017, Sanghvi et al. 2015). Turned round:

    energy burned per day = average intake - weight change per day x 7,700 kcal/kg

Rules, all from the research (docs/adr/0039):

* a window of 28 days: water and glycogen move the weight by 1-2 kg from
  day to day, a shorter window measures them, not the energy;
* the weight change is the slope of all weighings of the window (Sen's
  slope with its range, methods.trend_test; at least 10 weighings), never
  the first against the last day;
* at least 80 % of the days in the diary; a day with less than half of the
  window's median intake counts as incomplete (a forgotten meal looks like
  a deficit) and is left out;
* 7,700 kcal per kg is an approximation for weeks (Hall 2011); the range
  given comes from the weighings only, the diary's own errors (labels
  +-20 %, forgotten entries) are not in it.

What comes out is the energy burned *that fits the diary*: if entries are
regularly forgotten, the estimate is too low by as much. It is no measure of
the metabolism. Comparing it with the watch's estimate shows how far the
two disagree, not which one is right.
"""

from __future__ import annotations

from datetime import date, timedelta
from statistics import mean, median

KCAL_PER_KG = 7700
WINDOW = 28
MIN_DIARY_SHARE = 0.8
INCOMPLETE = 0.5  # of the window's median intake
MIN_WEIGHINGS = 10  # methods.TREND_MIN_POINTS


def estimate(intake: dict, burned: dict, weight: dict, end: date) -> dict:
    """The estimate for the 28 days up to ``end``. ``intake``, ``burned``,
    ``weight``: {day: value}. Returns {"ok": bool, "reasons": [...], ...}."""
    import pandas as pd

    from . import methods

    start = end - timedelta(days=WINDOW - 1)
    days = [start + timedelta(days=i) for i in range(WINDOW)]
    logged = {d: intake[d] for d in days if d in intake}
    usual = median(logged.values()) if logged else 0
    incomplete = sorted(d for d, v in logged.items() if v < INCOMPLETE * usual)
    valid = {d: v for d, v in logged.items() if d not in incomplete}
    weighed = {d: weight[d] for d in days if d in weight}
    result = {
        "ok": False,
        "start": start,
        "end": end,
        "days": WINDOW,
        "diary_days": len(valid),
        "incomplete": incomplete,
        "weighings": len(weighed),
        "reasons": [],
    }
    if len(valid) < MIN_DIARY_SHARE * WINDOW:
        result["reasons"].append("diary")
    if len(weighed) < MIN_WEIGHINGS:
        result["reasons"].append("weight")
    if result["reasons"]:
        return result
    series = pd.Series(weighed, dtype=float)
    series.index = pd.to_datetime(series.index)
    series = series.reindex(pd.date_range(start, end, freq="D"))
    trend = methods.trend_test(series)
    if trend is None:  # the weight did not change at all
        trend = {"slope": 0.0, "low": 0.0, "high": 0.0}
    per_day = trend["slope"] / 30
    eaten = mean(valid.values())
    value = eaten - per_day * KCAL_PER_KG
    result.update(
        {
            "ok": True,
            "intake": eaten,
            "weight_change": per_day * WINDOW,
            "value": value,
            # a steeper gain means less burned: the range turns round
            "low": eaten - trend["high"] / 30 * KCAL_PER_KG,
            "high": eaten - trend["low"] / 30 * KCAL_PER_KG,
        }
    )
    watch = [burned[d] for d in valid if d in burned]
    if len(watch) >= MIN_DIARY_SHARE * len(valid):
        result["watch"] = mean(watch)
        result["gap"] = result["watch"] - value
    return result


def series(intake: dict, burned: dict, weight: dict) -> tuple[dict, dict]:
    """For every day whose window meets the rules: the estimate, and the
    watch's estimate minus it (derived features)."""
    if not intake or not weight:
        return {}, {}
    first = max(min(intake), min(weight)) + timedelta(days=WINDOW - 1)
    last = min(max(intake), max(weight))
    values, gaps = {}, {}
    day = first
    while day <= last:
        found = estimate(intake, burned, weight, day)
        if found["ok"]:
            values[day] = float(found["value"])
            if "gap" in found:
                gaps[day] = float(found["gap"])
        day += timedelta(days=1)
    return values, gaps
