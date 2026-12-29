"""
Laboratory values as a table over the latest report days, with the reference range and the same neutral
mark as in the person's own list ("above the range", no red). Used by the report for an appointment and
by the view of professionals (design review 2026-12-08, DR-12): doctors expect the range next to the value.
"""

from __future__ import annotations

from core.numbers import shown

from .models import Concept, Observation


def flag(value: float, low, high) -> str:
    if low is not None and value < float(low):
        return "low"
    if high is not None and value > float(high):
        return "high"
    return ""


def _range(low, high, decimals: int) -> str:
    if low is None and high is None:
        return ""
    if low is None:
        return f"< {shown(high, decimals)}"
    if high is None:
        return f"> {shown(low, decimals)}"
    return f"{shown(low, decimals)}–{shown(high, decimals)}"


def table(subject_id, columns: int) -> dict | None:
    codes = list(Concept.objects.filter(domains__contains=["lab"]).values_list("code", flat=True))
    rows = list(
        Observation.objects.filter(subject_id=subject_id, concept_id__in=codes)
        .order_by("-day")
        .values("concept_id", "day", "value", "detail")[:600]
    )
    days = sorted({r["day"] for r in rows}, reverse=True)[:columns]
    if not days:
        return None
    concepts = Concept.objects.in_bulk({r["concept_id"] for r in rows})
    cells: dict = {}
    reference: dict = {}
    for r in rows:  # newest first: the first range found is the latest one
        detail = r["detail"] or {}
        low, high = detail.get("reference_low"), detail.get("reference_high")
        if (low is not None or high is not None) and r["concept_id"] not in reference:
            reference[r["concept_id"]] = (low, high)
        if r["day"] in days:
            cells.setdefault(r["concept_id"], {}).setdefault(r["day"], (float(r["value"]), low, high))
    found = []
    for code, by_day in sorted(cells.items(), key=lambda kv: str(concepts[kv[0]].name)):
        concept = concepts[code]
        row_cells = []
        for d in days:
            if d not in by_day:
                row_cells.append(None)
                continue
            value, low, high = by_day[d]
            row_cells.append({"value": shown(value, concept.decimals), "flag": flag(value, low, high)})
        low, high = reference.get(code, (None, None))
        found.append(
            {
                "name": concept.name,
                "unit": concept.unit,
                "cells": row_cells,
                "reference": _range(low, high, concept.decimals),
            }
        )
    return {"days": days, "rows": found}
