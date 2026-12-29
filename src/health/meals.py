"""
Meals of a day from the food diary (ADR-0056, ADR-0080): the entries of fddb
or YAZIO grouped by
meal, with energy and macronutrients per meal and for the day. Read from
the raw data (the common model keeps only the day's totals), so the same
code serves the person and, under the share's database rules, a nutrition
counsellor.
"""

from __future__ import annotations

from datetime import date, timedelta

from sources.models import RawRecord

KEYS = ("kcal", "fat", "carbs", "protein")
# Food diaries that store their day as {"entries": [...], "totals": {...}}; with
# several connected, the one seen last counts (never both: that would count twice).
DIARIES = ("fddb", "yazio")


def _number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def day(subject_id, when: date) -> dict | None:
    record = (
        RawRecord.objects.filter(
            subject_id=subject_id,
            source__in=DIARIES,
            data_type="diary",
            deleted_at__isnull=True,
            payload__day=when.isoformat(),
        )
        .order_by("-last_seen_at")
        .first()
    )
    if record is None or not record.payload.get("entries"):
        return None
    meals: dict = {}
    for entry in record.payload["entries"]:
        name = entry.get("meal") or ""
        meal = meals.setdefault(name, {"name": name, "entries": [], **{k: 0.0 for k in KEYS}})
        meal["entries"].append(
            {
                "name": entry.get("name", ""),
                "amount": entry.get("amount", ""),
                "time": entry.get("time", ""),
                **{k: _number(entry.get(k)) for k in KEYS},
            }
        )
        for k in KEYS:
            meal[k] += _number(entry.get(k)) or 0.0
    totals = {k: sum(m[k] for m in meals.values()) for k in KEYS}
    return {"day": when, "meals": list(meals.values()), "totals": totals}


def days(subject_id, last: date, count: int = 7) -> list[dict]:
    found = [day(subject_id, last - timedelta(days=i)) for i in range(count)]
    return [d for d in found if d]
