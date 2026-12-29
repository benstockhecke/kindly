"""
Estimated nutrients of a day (ADR-0089): every diary entry whose name the
directory or the code can place gets the values of its food, scaled to the
amount eaten. The amount comes from the entry ("150 g", "200 ml"); without
it, from the energy: the diary knows the entry's kcal, the table the kcal
per 100 g. The diary's own numbers (energy, fat, carbohydrates, protein,
sugar, fibre, alcohol, salt) stay as they are and are not estimated again.

Computed when it is shown, from the raw diary and the shared directory, so a
better match later improves every day at once. Names nobody has looked at yet
mark the person as pending for the assistant process (matching.py).
"""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import date, timedelta

from .matching import in_code, known, normalize
from .models import Food, Pending
from .nutrients import FROM_DIARY, GROUP_ORDER, HIDDEN, OPEN, catalog, group, name, unit

AMOUNT = re.compile(r"(\d+(?:[.,]\d+)?)\s*(kg|g|ml|l)\b", re.IGNORECASE)
FACTOR = {"g": 1, "ml": 1, "kg": 1000, "l": 1000}


def grams(entry: dict, food: Food) -> float | None:
    found = AMOUNT.findall(str(entry.get("amount") or ""))
    if found:
        number, kind = found[-1]  # "1 Stück (120 g)": the grams in brackets
        from core.numbers import parse_or_none

        amount = parse_or_none(number, language="de")
        return amount * FACTOR[kind.lower()] if amount is not None else None
    kcal = entry.get("kcal")
    if isinstance(kcal, (int, float)) and kcal > 0 and food.kcal and food.kcal >= 5:
        return kcal / food.kcal * 100
    return None


def foods_for(names, subject_id=None) -> dict[str, Food | None]:
    """Food per normalised name: from the directory, else in code; unknown names mark the person as pending."""
    directory = known(names)
    found, unknown = {}, False
    for raw in names:
        key = normalize(raw)
        if not key or key in found:
            continue
        if key in directory:
            found[key] = directory[key].food
            continue
        pk = in_code(key)
        found[key] = Food.objects.filter(pk=pk).first() if pk else None
        unknown = True
    if unknown and subject_id is not None:
        from django.db import transaction

        try:
            with transaction.atomic(using="data"):
                Pending.objects.get_or_create(subject_id=subject_id)
        except Exception:  # noqa: BLE001 - only a hint for later; never blocks the page
            pass
    return found


def day(subject_id, when: date, meals_day: dict | None = None) -> dict | None:
    from health import meals

    found = meals_day if meals_day is not None else meals.day(subject_id, when)
    if not found:
        return None
    entries = [e for m in found["meals"] for e in m["entries"]]
    foods = foods_for([e.get("name") for e in entries], subject_id)
    totals: dict[str, float] = defaultdict(float)
    kcal_all = kcal_matched = 0.0
    matched = []
    for entry in entries:
        kcal = entry.get("kcal") if isinstance(entry.get("kcal"), (int, float)) else 0.0
        kcal_all += kcal
        food = foods.get(normalize(entry.get("name")))
        amount = grams(entry, food) if food else None
        if food is None or not amount:
            continue
        kcal_matched += kcal
        matched.append(
            {"entry": entry.get("name", ""), "food": str(food), "source": food.source, "grams": round(amount)}
        )
        for key, value in (food.values or {}).items():
            if key not in FROM_DIARY:
                totals[key] += value * amount / 100
    return {
        "totals": dict(totals),
        "matched": matched,
        "entries": len(entries),
        "coverage": round(100 * kcal_matched / kcal_all) if kcal_all else (100 if matched else 0),
    }


def rows(totals: dict) -> list[dict]:
    """For showing: grouped, in the order of the table, with names and units."""
    order = {g: i for i, g in enumerate(GROUP_ORDER)}
    keys = list(catalog())
    found = [
        {
            "key": k,
            "name": name(k),
            "unit": unit(k),
            "group": group(k),
            "group_de": catalog()[k].get("group_de", ""),
            "amount": v,
        }
        for k, v in totals.items()
        if k in catalog() and k not in HIDDEN and v > 0
    ]
    found.sort(key=lambda r: (order.get(r["group_de"], 99), r["group_de"], keys.index(r["key"])))
    grouped: list[dict] = []
    for r in found:
        if not grouped or grouped[-1]["group"] != r["group"]:
            grouped.append({"group": r["group"], "rows": [], "open": len(grouped) < OPEN})
        amount, shown_unit = readable(r["amount"], r["unit"])
        grouped[-1]["rows"].append({**r, "shown": shown(amount), "unit": shown_unit})
    return grouped


def readable(value: float, unit_: str) -> tuple[float, str]:
    """1371 µg reads better as 1.37 mg."""
    steps = ["µg", "mg", "g"]
    while unit_ in steps[:-1] and value >= 1000:
        value, unit_ = value / 1000, steps[steps.index(unit_) + 1]
    return value, unit_


def shown(value: float) -> str:
    if value >= 100:
        return f"{value:.0f}"
    if value >= 10:
        return f"{value:.1f}".replace(".", ",")
    if value >= 0.1:
        return f"{value:.2f}".replace(".", ",")
    return f"{value:.3f}".replace(".", ",")


def average(subject_id, last: date, days: int) -> dict:
    """Average per day over the days with a diary, and those days' coverage."""
    from health import meals

    sums: dict[str, float] = defaultdict(float)
    used, coverage = 0, []
    for i in range(days):
        found = day(subject_id, last - timedelta(days=i), meals.day(subject_id, last - timedelta(days=i)))
        if not found:
            continue
        used += 1
        coverage.append(found["coverage"])
        for k, v in found["totals"].items():
            sums[k] += v
    return {
        "days": used,
        "totals": {k: v / used for k, v in sums.items()} if used else {},
        "coverage": round(sum(coverage) / len(coverage)) if coverage else 0,
    }
