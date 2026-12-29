"""
Goals and self-experiments (ADR-0055).

Goal: where a value stands (the mean of the last 7 days with a value),
where it is heading (Sen's slope of the last 8 weeks, analysis.methods),
when it would arrive at that pace, and whether the pace needed by the
chosen day is realistic (weight: at most about 1 % of the body weight a
week, the usual advice).

Self-experiment: the days of the change against the days before it, per
value: the difference of the means, its size in standard deviations
(Hedges' g) and a test that accounts for neighbouring days being alike
(Welch's t with the effective number of days from the lag-1
autocorrelation). The page says plainly what such a comparison cannot
show: expectation, other changes at the same time, chance.
"""

from __future__ import annotations

import math
from datetime import date, timedelta
from statistics import mean, stdev

from health.models import Concept, Observation
from health.series import per_day

WEIGHT = "loinc:29463-7"
SAMPLE = 7
TREND_DAYS = 56


def daily(subject_id, code, start: date, end: date) -> dict:
    rows = list(
        Observation.objects.filter(subject_id=subject_id, concept_id=code, day__gte=start, day__lte=end).values(
            "concept_id", "day", "value", "source", "provenance"
        )
    )
    return {d: v for d, (v, _s) in per_day(rows).get(code, {}).items()}


def current(subject_id, code, today: date):
    days = daily(subject_id, code, today - timedelta(days=60), today)
    recent = [days[d] for d in sorted(days)[-SAMPLE:]]
    return mean(recent) if recent else None


def goal_status(goal, today: date) -> dict:
    import pandas as pd

    from analysis.methods import trend_test

    concept = Concept.objects.filter(code=goal.concept).first()
    now = current(goal.subject_id, goal.concept, today)
    result = {"goal": goal, "concept": concept, "now": now, "reached": False}
    if now is None or concept is None:
        return result
    down = goal.target < (goal.start_value if goal.start_value is not None else now)
    result["down"] = down
    result["reached"] = now <= goal.target if down else now >= goal.target
    days = daily(goal.subject_id, goal.concept, today - timedelta(days=TREND_DAYS), today)
    if len(days) >= 10:
        series = pd.Series(days, dtype=float)
        series.index = pd.to_datetime(series.index)
        trend = trend_test(series.reindex(pd.date_range(min(days), max(days), freq="D")))
        if trend is not None:
            per_week = trend["slope"] / 30 * 7
            result["per_week"] = round(per_week, max(1, concept.decimals))
            toward = per_week < 0 if down else per_week > 0
            if toward and not result["reached"] and abs(per_week) > 1e-9:
                result["eta"] = today + timedelta(days=round(abs(now - goal.target) / abs(per_week) * 7))
    if goal.by_date and not result["reached"]:
        weeks = max(1 / 7, (goal.by_date - today).days / 7)
        needed = abs(now - goal.target) / weeks
        result["needed"] = round(needed, max(1, concept.decimals))
        if goal.concept == WEIGHT:
            result["too_fast"] = needed > 0.01 * now
    return result


def _effective(values) -> float:
    n = len(values)
    if n < 3:
        return n
    m = mean(values)
    squares = sum((v - m) ** 2 for v in values)
    if squares == 0:
        return n
    r = sum((a - m) * (b - m) for a, b in zip(values, values[1:])) / squares
    r = max(0.0, min(0.9, r))
    return max(2.0, n * (1 - r) / (1 + r))


def compare(before: list, during: list) -> dict | None:
    """The difference of two phases of a self-experiment."""
    from scipy import stats

    if len(before) < 5 or len(during) < 5:
        return None
    m1, m2 = mean(before), mean(during)
    s1, s2 = stdev(before), stdev(during)
    pooled = math.sqrt(((len(before) - 1) * s1**2 + (len(during) - 1) * s2**2) / (len(before) + len(during) - 2))
    g = (m2 - m1) / pooled if pooled else 0.0
    g *= 1 - 3 / (4 * (len(before) + len(during)) - 9)  # Hedges' correction
    n1, n2 = _effective(before), _effective(during)
    se = math.sqrt(s1**2 / n1 + s2**2 / n2) if (s1 or s2) else 0.0
    if se == 0:
        p = 1.0 if m1 == m2 else 0.0
    else:
        t = (m2 - m1) / se
        df = (s1**2 / n1 + s2**2 / n2) ** 2 / ((s1**2 / n1) ** 2 / max(1, n1 - 1) + (s2**2 / n2) ** 2 / max(1, n2 - 1))
        p = float(2 * stats.t.sf(abs(t), df))
    return {
        "before": m1,
        "during": m2,
        "difference": m2 - m1,
        "g": g,
        "p": p,
        "n_before": len(before),
        "n_during": len(during),
    }


def verdict(result: dict | None) -> str:
    if result is None:
        return "few"
    if result["p"] < 0.05 and abs(result["g"]) >= 0.5:
        return "clear"
    if result["p"] < 0.2 and abs(result["g"]) >= 0.3:
        return "maybe"
    return "none"


def experiment_result(experiment, today: date) -> list[dict]:
    start = experiment.start
    end = min(today, start + timedelta(days=experiment.days - 1))
    base_start = start - timedelta(days=experiment.baseline_days)
    concepts = Concept.objects.in_bulk(list(experiment.outcomes))
    found = []
    for code in experiment.outcomes:
        if code not in concepts:
            continue
        values = daily(experiment.subject_id, code, base_start, end)
        before = [v for d, v in sorted(values.items()) if d < start]
        during = [v for d, v in sorted(values.items()) if d >= start]
        result = compare(before, during) if start <= today else None
        found.append({"concept": concepts[code], "result": result, "verdict": verdict(result)})
    return found
