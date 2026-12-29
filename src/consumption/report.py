"""The part of the report for counselling (Zielgruppen Z0.5, Z2): drinks per week of the chosen period."""

from __future__ import annotations

from datetime import timedelta

from .mappers import GRAMS, STANDARD_DRINK
from .service import FDDB, _daily


def weeks(subject_id, start, end) -> dict | None:
    own, fddb = _daily(subject_id, GRAMS, start, end), _daily(subject_id, FDDB, start, end)
    days = {d: own.get(d, fddb.get(d)) for d in set(own) | set(fddb)}
    if not days:
        return None
    rows, first = [], start
    while first <= end:
        last = min(first + timedelta(days=6), end)
        part = {d: v for d, v in days.items() if first <= d <= last}
        rows.append(
            {
                "first": first,
                "last": last,
                "grams": round(sum(part.values())) if part else None,
                "drinks": round(sum(part.values()) / STANDARD_DRINK, 1) if part else None,
                "entered": len(part),
                "without": sum(1 for v in part.values() if v == 0),
            }
        )
        first = last + timedelta(days=1)
    return {"rows": rows}
