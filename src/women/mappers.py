"""
The day's entry of women's health (ADR-0053), a raw record of the source
"kindly", one per day:

    {"day": "2026-12-04", "bleeding": 0-4, "cramps": 0-3, "symptoms": [...],
     "bbt": 36.45, "lh": 0|1, "hot_flushes": n, "night_sweats": 0-3,
     "hot_flush_severity": 1-3, "hot_flush_bother": 0-3, "triggers": [...]}

Numbers become values; the lists of symptoms and possible triggers stay in the record.
"""

from __future__ import annotations

from datetime import date

from health.manual import SOURCE
from health.mapping import Obs, Result, mapper, number
from health.models import Provenance

FIELDS = {
    "bleeding": ("kindly:women.bleeding", 0, 4),
    "cramps": ("kindly:women.cramps", 0, 3),
    "bbt": ("kindly:women.bbt", 35, 38.5),
    "lh": ("kindly:women.lh", 0, 1),
    "hot_flushes": ("kindly:women.hot_flushes", 0, 50),
    "night_sweats": ("kindly:women.night_sweats", 0, 3),
    "hot_flush_severity": ("kindly:women.hot_flush_severity", 1, 3),
    "hot_flush_bother": ("kindly:women.hot_flush_bother", 0, 3),
}


@mapper(SOURCE, "women_day", 1)
def day_entry(payload, record):
    try:
        day = date.fromisoformat(payload.get("day") or "")
    except ValueError:
        return Result(Provenance.SELF)
    observations = []
    for key, (concept, low, high) in FIELDS.items():
        value = number(payload.get(key))
        if value is not None and low <= value <= high:
            observations.append(Obs(concept, value, day))
    return Result(Provenance.SELF, observations=observations)
