"""
The weekly card (ADR-0042): seven days of the diary in one table, like the
card many therapies work with, plus what a therapist looks at first:

* mood and energy per day (mean of the moments) and how much the mood moves
  from one entry to the next (mean absolute successive difference: the
  usual measure of affective instability, in points of the 0-100 scale);
* tension: the highest of the day (moments and evening review);
* skills: how often used, whether they helped;
* urges and self-harm: only when that area is shared on its own;
* activities: planned, done, pleasure and sense of achievement;
* sleep duration and steps from the sources, for context;
* on how many days there were entries at all (gaps are normal).

Built only from values (observations), never from notes, so the same code
serves the person and, under the share's database rules, the other side.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from statistics import mean

from django.utils.translation import gettext_lazy as _

from core.numbers import shown
from health.models import Concept, Observation
from health.series import per_day

MOOD, ENERGY, TENSION, TENSION_MAX = (
    "kindly:mind.mood",
    "kindly:mind.energy",
    "kindly:mind.tension",
    "kindly:mind.tension_max",
)
SLEEP, STEPS = "loinc:93832-4", "loinc:41950-7"

# (code(s), label, how a day is summed up, sensitive)
ROWS = [
    ((MOOD,), _("Mood (mean)"), "mean", False),
    ((ENERGY,), _("Energy (mean)"), "mean", False),
    ((TENSION, TENSION_MAX), _("Highest tension"), "max", False),
    (("kindly:mind.skills_used",), _("Skills used"), "sum", False),
    (("kindly:mind.skill_help",), _("Skills helped (0-100)"), "mean", False),
    (("kindly:mind.urge_selfharm",), _("Urge to harm myself (0-5)"), "max", True),
    (("kindly:mind.urge_suicide",), _("Thoughts of not wanting to live (0-5)"), "max", True),
    (("kindly:mind.urge_substance",), _("Urge for alcohol or drugs (0-5)"), "max", True),
    (("kindly:mind.selfharm",), _("Self-harm"), "yes", True),
    (("kindly:mind.activities_done",), _("Activities done"), "sum", False),
    (("kindly:mind.activities_planned",), _("Activities planned"), "sum", False),
    (("kindly:mind.pleasure",), _("Pleasure (0-10)"), "mean", False),
    (("kindly:mind.mastery",), _("Sense of achievement (0-10)"), "mean", False),
    (("kindly:mind.day",), _("The day overall"), "mean", False),
    (("kindly:mind.rested",), _("Woke up rested"), "mean", False),
]


def monday(day: date) -> date:
    return day - timedelta(days=day.weekday())


def _summed(values: list, how: str):
    if not values:
        return None
    if how == "mean":
        return round(mean(values))
    if how == "max":
        return round(max(values))
    if how == "sum":
        return round(sum(values))
    return _("yes") if max(values) >= 1 else _("no")


def build(subject_id, start: date, *, with_urges: bool) -> dict:
    """The card for the week from ``start`` (a Monday)."""
    days = [start + timedelta(days=i) for i in range(7)]
    codes = {c for row in ROWS for c in row[0]}
    rows = list(
        Observation.objects.filter(subject_id=subject_id, day__gte=days[0], day__lte=days[-1], concept_id__in=codes)
        .order_by("start")
        .values("concept_id", "day", "value", "start")
    )
    by_code_day = defaultdict(lambda: defaultdict(list))
    for row in rows:
        by_code_day[row["concept_id"]][row["day"]].append(float(row["value"]))
    table = []
    for row_codes, label, how, sensitive in ROWS:
        if sensitive and not with_urges:
            continue
        cells = [_summed([v for c in row_codes for v in by_code_day[c].get(d, [])], how) for d in days]
        if any(c is not None for c in cells):
            table.append({"label": label, "cells": cells})
    # context from the sources, by the person's order of the sources
    context = list(
        Observation.objects.filter(
            subject_id=subject_id, day__gte=days[0], day__lte=days[-1], concept_id__in=[SLEEP, STEPS]
        ).values("concept_id", "day", "value", "source", "provenance")
    )
    daily = per_day(context)
    concepts = Concept.objects.in_bulk([SLEEP, STEPS])
    for code in (SLEEP, STEPS):
        if daily.get(code):
            concept = concepts[code]
            cells = [daily[code][d][0] if d in daily[code] else None for d in days]
            cells = [shown(v, 1 if concept.decimals else 0) if v is not None else None for v in cells]
            table.append({"label": concept.name, "cells": cells, "context": True})
    moods = [float(r["value"]) for r in rows if r["concept_id"] == MOOD]
    entry_days = {r["day"] for r in rows if r["concept_id"] in (MOOD, ENERGY, TENSION)}
    summary = {
        "mood": round(mean(moods)) if moods else None,
        # affective instability: mean absolute change from one entry to the next
        "instability": round(mean(abs(b - a) for a, b in zip(moods, moods[1:]))) if len(moods) > 2 else None,
        "entry_days": len(entry_days),
        "moments": len({r["start"] for r in rows if r["concept_id"] in (MOOD, ENERGY, TENSION) and r["start"]}),
    }
    return {"days": days, "rows": table, "summary": summary, "with_urges": with_urges}
