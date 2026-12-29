"""
Daily values of a quantity (layer 4, ADR-0015): one value per day, shared by
the pages and the analysis so both always agree.

Per day own entries win (ADR-0039), then the most reliable kind of source
(laboratory > medical device > wearable > app > estimate > own statement). If that source has several
values on the day, amounts (training minutes, volume, ...) are added up and
everything else is averaged; two sources of the same training are never
counted twice.
"""

from __future__ import annotations

from collections import defaultdict

ADDITIVE = {
    "kindly:training.duration",
    "kindly:training.volume",
    "kindly:training.sets",
    "kindly:training.distance",
    "kindly:training.energy",
    "kindly:training.load",
    "kindly:training.elevation_gain",
    *(f"kindly:training.hr_zone{z}" for z in range(1, 6)),
    "kindly:polar.training_load",  # Polar (ADR-0097): one value per training
    # diary (ADR-0042): counts per entry add up over the day
    "kindly:mind.skills_used",
    "kindly:mind.activities_planned",
    "kindly:mind.activities_done",
    # calendars (ADR-0090): one value per appointment
    "kindly:calendar.busy",
    "kindly:calendar.count",
    "kindly:calendar.evening",
    # task services (ADR-0091): one value per completed task
    "kindly:tasks.done",
    # habits (ADR-0092): one value per habit and day
    "kindly:habits.due",
    "kindly:habits.kept",
}


OWN = "kindly"  # health.manual.SOURCE (not imported: series is loaded early)


def per_day(rows, prefer: dict | None = None) -> dict:
    """``rows``: dicts with concept_id, day, value, source, provenance.
    ``prefer``: {concept code: [sources]}, the person's order (health/
    priority.py), which comes before the basic rule. Own entries (source
    "kindly") come first by default: an entry made by hand is a deliberate
    measurement or correction (ADR-0039); the person's order can place them
    elsewhere.
    Returns {concept code: {day: (value, source)}}."""
    from .models import PROVENANCE_ORDER

    prefer = prefer or {}

    def rank(row):
        p, order = row["provenance"], prefer.get(row["concept_id"], ())
        if row["source"] in order:
            place = order.index(row["source"])
        else:  # own entries first unless the person placed them (ADR-0039)
            place = -1 if row["source"] == OWN else len(order)
        return (place, PROVENANCE_ORDER.index(p) if p in PROVENANCE_ORDER else len(PROVENANCE_ORDER), row["source"])

    grouped: dict = defaultdict(lambda: defaultdict(list))
    for row in rows:
        grouped[row["concept_id"]][row["day"]].append(row)
    result: dict = {}
    for code, days in grouped.items():
        values = {}
        for day, candidates in days.items():
            best = min(candidates, key=rank)
            chosen = [float(r["value"]) for r in candidates if r["source"] == best["source"]]
            values[day] = (sum(chosen) if code in ADDITIVE else sum(chosen) / len(chosen), best["source"])
        result[code] = values
    return result
