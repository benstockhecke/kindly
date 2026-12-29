"""
The entries of men's health and of the sleep diary become values (ADR-0068).

    men_day:     {"day", "nocturia": 0-10, "erection": 0-3, "desire": 0-3,
                  "energy": 0-3, "complaints": [...]}
    sleep_diary: {"day" (of waking up), "bed": "23:10", "wake": "06:30",
                  "up": "06:45", "latency": min, "awake": min, "quality": 1-5}

Lists stay in the record; numbers become values.
"""

from __future__ import annotations

from datetime import date

from health.manual import SOURCE
from health.mapping import Obs, Result, mapper, number
from health.models import Provenance

from .days import MEN, SLEEP, night

MEN_FIELDS = {
    "nocturia": ("kindly:men.nocturia", 0, 10),
    "erection": ("kindly:men.erection", 0, 3),
    "desire": ("kindly:men.desire", 0, 3),
    "energy": ("kindly:men.energy", 0, 3),
}


def _day(payload):
    try:
        return date.fromisoformat(payload.get("day") or "")
    except ValueError:
        return None


@mapper(SOURCE, MEN, 1)
def men_day(payload, record):
    day = _day(payload)
    if day is None:
        return Result(Provenance.SELF)
    observations = []
    for key, (concept, low, high) in MEN_FIELDS.items():
        value = number(payload.get(key))
        if value is not None and low <= value <= high:
            observations.append(Obs(concept, value, day))
    return Result(Provenance.SELF, observations=observations)


@mapper(SOURCE, SLEEP, 1)
def sleep_diary(payload, record):
    day = _day(payload)
    if day is None:
        return Result(Provenance.SELF)
    observations = []
    found = night(payload)
    if found:
        observations += [
            Obs("kindly:sleepdiary.in_bed", round(found["in_bed"] / 60, 2), day),
            Obs("kindly:sleepdiary.asleep", round(found["asleep"] / 60, 2), day),
            Obs("kindly:sleepdiary.efficiency", found["efficiency"], day),
        ]
    for key, concept, low, high in (
        ("latency", "kindly:sleepdiary.latency", 0, 600),
        ("awake", "kindly:sleepdiary.awake", 0, 600),
        ("quality", "kindly:sleepdiary.quality", 1, 5),
    ):
        value = number(payload.get(key))
        if value is not None and low <= value <= high:
            observations.append(Obs(concept, value, day))
    return Result(Provenance.SELF, observations=observations)
