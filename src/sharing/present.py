"""
What a person sees of someone's shared data (ADR-0033): the same for a
share to an account and for a guest with a link, built only from rows the
database lets through (Row-Level Security). Which parts appear is the
sharing person's choice (``Share.items``); professional relations get the
view made for work: a daily table and the download.
"""

from __future__ import annotations

import csv
import io
from datetime import timedelta

from django.db.models import Count, Max
from django.utils import formats, timezone
from django.utils.translation import gettext as _

from .domains import DOMAINS, SHORT

HISTORY_DAYS = 90
TABLE_DAYS = 14
SPARK_W, SPARK_H = 240, 44


def _daily(subject_id, since=None) -> tuple[dict, dict]:
    """{code: {day: value}} of the visible quantities, and the concepts; from ``since`` on if given
    (DA-12: the start page of a professional reads a window per person, not every year)."""
    from health.models import Observation, catalogue
    from health.series import per_day

    concepts = catalogue()
    rows = Observation.objects.filter(subject_id=subject_id)
    if since is not None:
        rows = rows.filter(day__gte=since)
    rows = rows.values("concept_id", "day", "value", "source", "provenance")
    data = {
        code: {d: v for d, (v, _s) in days.items()}
        for code, days in per_day(rows).items()
        if code in concepts and concepts[code].kind == "quantity"
    }
    return data, concepts


def _fmt(value, concept) -> str:
    from health.units import CLOCK_CODES, amount, is_duration

    if is_duration(concept.unit, concept.code) or concept.code in CLOCK_CODES:  # "6 h 40 min", not 6,67 (FA-08)
        return amount(value, concept.unit, concept.decimals, code=concept.code)
    return formats.number_format(round(value, concept.decimals), concept.decimals, force_grouping=True)


def spark(days: dict) -> str:
    """A small line as SVG points (no JavaScript, also for guests)."""
    if len(days) < 2:
        return ""
    ordered = sorted(days.items())
    first = ordered[0][0]
    span = max((ordered[-1][0] - first).days, 1)
    values = [v for _d, v in ordered]
    low, high = min(values), max(values)
    rng = (high - low) or 1
    return " ".join(
        f"{(d - first).days / span * SPARK_W:.1f},{SPARK_H - 4 - (v - low) / rng * (SPARK_H - 8):.1f}"
        for d, v in ordered
    )


def _normal(data: dict, concepts: dict, subject_id=None) -> list[dict]:
    """The person's normal ranges (ADR-0028) from the shared values."""
    import pandas as pd

    from analysis import methods
    from analysis.recipes import NORMAL_VALUES
    from health.assess import rated

    words = {
        "below": _("below the personal normal range"),
        "above": _("above the personal normal range"),
        "within": _("within the personal normal range"),
    }
    items = []
    for feature, log, worse in NORMAL_VALUES:
        code = feature.removeprefix("obs:")
        if code not in data or code not in concepts or not rated(code, subject_id):
            continue
        series = pd.Series(data[code], dtype=float)
        series.index = pd.to_datetime(series.index)
        series = series.reindex(pd.date_range(series.index.min(), series.index.max(), freq="D"))
        result = methods.normal_range(series, 60, log)
        if result.get("reason"):
            continue
        latest, concept = result["latest"], concepts[code]
        items.append(
            {
                "name": concept.name,
                "code": code,
                "worse": worse,
                "state": latest["state"],
                "words": words[latest["state"]],
                "value": _fmt(latest["value"], concept),
                "low": _fmt(latest["low"], concept),
                "high": _fmt(latest["high"], concept),
                "unit": _unit(concept),
                "day": _day(latest["day"]),
            }
        )
    return items


def _day(value):
    """The normal range gives its day as ISO text; the pages need a date (FUI-11)."""
    from datetime import date

    return date.fromisoformat(value[:10]) if isinstance(value, str) else value


def _unit(concept) -> str:
    from health.units import shown_unit

    return shown_unit(concept.unit, concept.code)  # "6 h 40 min" carries its unit


FOCUS_DAYS = 30


def focus(
    data: dict, concepts: dict, key: str, normal: list | None = None, agreed: list | None = None, since=None
) -> dict:
    """The values the role looks at first (sharing/roles.py), as far as shared, each summed up by its kind
    (sharing/kinds.py, E4): a measurement as its 7-day average, a yes or no as days of 7, a level as the highest,
    blood pressure as one pair; a small line of 30 days (or since ``since``), the normal range where the role is a
    health profession (E8). ``agreed``: the focus the professional asked for and the person approved (ADR-0036);
    it replaces the role's usual one, with reasons."""
    from health.value_kinds import MEASURE, PAIR

    from . import kinds
    from .roles import view_of

    role = view_of(key)
    name, codes, with_lab = role.view_name, list(role.focus), role.with_lab
    reasons = {}
    if agreed:
        name, with_lab = _("Agreed focus"), False
        codes = [e["code"] for e in agreed if isinstance(e, dict) and e.get("code")]
        reasons = {e["code"]: e.get("reason", "") for e in agreed if isinstance(e, dict) and e.get("code")}
    labs = []
    if with_lab is True:
        from health.priority import area_of

        labs = sorted(c for c in data if c in concepts and area_of(concepts[c]) == "lab" and c not in codes)
    elif with_lab:  # only these laboratory values (diabetes counselling: HbA1c, 5.10)
        labs = [c for c in with_lab if c not in codes]
    states = {n["code"]: n for n in (normal or [])}
    today = timezone.localdate()
    start = since or (today - timedelta(days=FOCUS_DAYS - 1))
    rows, done = [], set()
    for code in codes:
        if code in done:
            continue
        found = kinds.summary(code, data, concepts, today)
        if found is None:
            continue
        done |= kinds.covers(code)
        n = states.get(code) if role.clinical and found["kind"] == MEASURE else None
        if n is not None and not found["stale"]:  # one 7-day average on the whole page (FA-04): the normal range's
            found["main"] = n["value"]
        line = data.get(found["code"]) or data.get(code) or {}
        rows.append(
            {
                **found,
                "reason": reasons.get(code, ""),
                "normal": None if found["stale"] else n,
                "pair": found["kind"] == PAIR,
                "points": spark({d: v for d, v in line.items() if d >= start}),
            }
        )
    lab_rows = []
    for code in labs:
        found = kinds.summary(code, data, concepts, today)
        if found is not None:
            lab_rows.append({**found, "points": spark(data[code]), "normal": None, "reason": ""})
    return {
        "key": key,
        "name": name,
        "rows": rows,
        "labs": lab_rows,
        "agreed": bool(reasons),
        "clinical": role.clinical,
    }


BP_DAYS, USE_WEEKS = 14, 4
BP_W, BP_H = 280, 90


def bp_points(subject_id, today) -> dict | None:
    """Every blood pressure measurement of the last 14 days as a point, systolic and diastolic, without limit lines
    (5.9: no thresholds, docs/zweckbestimmung.md)."""
    from health.models import Observation

    from .roles import DIA, SYS

    start = today - timedelta(days=BP_DAYS - 1)
    rows = list(
        Observation.objects.filter(subject_id=subject_id, concept_id__in=(SYS, DIA), day__gte=start).values(
            "concept_id", "day", "value", "start"
        )
    )
    if not rows:
        return None
    low, high = min(r["value"] for r in rows), max(r["value"] for r in rows)
    span = (high - low) or 1

    def place(r):
        hour = timezone.localtime(r["start"]).hour + timezone.localtime(r["start"]).minute / 60 if r["start"] else 12
        x = ((r["day"] - start).days + hour / 24) / BP_DAYS * BP_W
        # as text with a point: the template would write a German decimal comma, which SVG does not read
        return {
            "x": f"{x:.1f}",
            "y": f"{BP_H - 6 - (r['value'] - low) / span * (BP_H - 12):.1f}",
            "value": round(r["value"]),
            "day": r["day"],
        }

    return {
        "sys": [place(r) for r in rows if r["concept_id"] == SYS],
        "dia": [place(r) for r in rows if r["concept_id"] == DIA],
        "low": round(low),
        "high": round(high),
        "start": start,
        "end": today,
        "count": sum(1 for r in rows if r["concept_id"] == SYS),
    }


def use_calendar(subject_id, today) -> dict | None:
    """The last four weeks as a grid (5.8, like the Timeline Followback of counselling, Sobell & Sobell 1992): a day
    with use filled, drinks as a number, the urge as the size of a dot; days since the last use beside."""
    from collections import defaultdict

    from health.models import Observation

    from .roles import DRINKS, URGE, USED

    first = today - timedelta(days=today.weekday()) - timedelta(weeks=USE_WEEKS - 1)
    found = defaultdict(dict)
    for r in Observation.objects.filter(
        subject_id=subject_id, concept_id__in=(USED, DRINKS, URGE), day__gte=first
    ).values("concept_id", "day", "value"):
        found[r["day"]][r["concept_id"]] = max(found[r["day"]].get(r["concept_id"], 0), r["value"])
    if not found:
        return None
    weeks = []
    for w in range(USE_WEEKS):
        days = []
        for d in range(7):
            day = first + timedelta(weeks=w, days=d)
            values = found.get(day, {})
            days.append(
                {
                    "day": day,
                    "future": day > today,
                    "entered": bool(values),
                    "used": values.get(USED, 0) >= 0.5 or values.get(DRINKS, 0) > 0,
                    "drinks": round(values[DRINKS], 1) if values.get(DRINKS) else None,
                    "urge": round(values[URGE]) if URGE in values else None,
                }
            )
        weeks.append({"start": first + timedelta(weeks=w), "days": days})
    used = sorted(d for d, v in found.items() if v.get(USED, 0) >= 0.5 or v.get(DRINKS, 0) > 0)
    return {
        "weeks": weeks,
        "since": (today - used[-1]).days if used else None,
        "any_urge": any(URGE in v for v in found.values()),
    }


def view(share, subject_id, viewer=None, sections=(), focus_since=None) -> dict:
    """Everything the person view shows, by the share's items; on top the
    values the viewer's role looks at first; the role's own sections (sharing/roles.py) as far as shared."""
    from health.priority import area_of

    from .profiles import profile_key

    items = set(share.items or [])
    data, concepts = _daily(subject_id)
    today = timezone.localdate()
    result = {
        "items": items,
        "areas": [SHORT.get(d, DOMAINS.get(d, d)) for d in share.domains],
        "professional": share.professional,
    }
    codes = sorted(data, key=lambda c: (area_of(concepts[c]), concepts[c].name))
    if "values" in items:
        values = []
        for code in codes:
            day = max(data[code])
            values.append(
                {
                    "code": code,
                    "name": concepts[code].name,
                    "area": DOMAINS.get(area_of(concepts[code]), ""),
                    "value": _fmt(data[code][day], concepts[code]),
                    "unit": _unit(concepts[code]),
                    "day": day,
                }
            )
        result["values"] = values
    if "history" in items:
        since = today - timedelta(days=HISTORY_DAYS)
        history = []
        for code in codes:
            recent = {d: v for d, v in data[code].items() if d >= since}
            if len(recent) >= 3:
                values = list(recent.values())
                history.append(
                    {
                        "name": concepts[code].name,
                        "points": spark(recent),
                        "unit": _unit(concepts[code]),
                        "low": _fmt(min(values), concepts[code]),
                        "high": _fmt(max(values), concepts[code]),
                        "count": len(recent),
                    }
                )
        result["history"] = history
    if "normal" in items:
        result["normal"] = _normal(data, concepts, subject_id)
    if items & {"values", "history", "normal", "table"}:
        result["focus"] = focus(
            data, concepts, profile_key(share, viewer), result.get("normal"), agreed=share.focus, since=focus_since
        )
        if "training_week" in sections:
            from . import kinds

            result["training_week"] = [
                t
                for t in (
                    kinds.summary(c, data, concepts, today) for c in (kinds.SESSIONS, kinds.MINUTES, kinds.LOAD_WEEK)
                )
                if t
            ]
        if "bp_points" in sections:
            result["bp_points"] = bp_points(subject_id, today)
        if "use_calendar" in sections:
            result["use_calendar"] = use_calendar(subject_id, today)
    if "table" in items:
        days = [today - timedelta(days=n) for n in range(TABLE_DAYS)]
        columns = [c for c in codes if any(d in data[c] for d in days)]
        result["table"] = {
            "columns": [{"name": concepts[c].name, "unit": _unit(concepts[c])} for c in columns],
            "rows": [
                {"day": d, "cells": [_fmt(data[c][d], concepts[c]) if d in data[c] else "" for c in columns]}
                for d in days
            ],
        }
    if "sources" in items:
        from sources.models import RawRecord

        from .views import _labels

        labels = _labels()
        summary = list(
            RawRecord.objects.filter(subject_id=subject_id, deleted_at__isnull=True)
            .values("source", "data_type")
            .annotate(count=Count("id"), latest=Max("occurred_at"))
        )
        for row in summary:
            row["source_label"], row["type_label"] = labels.get(
                (row["source"], row["data_type"]), (row["source"], row["data_type"])
            )
        result["sources"] = summary
    return result


def csv_export(subject_id) -> str:
    """All shared daily values as a table: one row per day and value."""
    data, concepts = _daily(subject_id)
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";")
    writer.writerow(["day", "code", "name", "value", "unit"])
    from health.units import label

    for code in sorted(data):
        concept = concepts[code]
        for day, value in sorted(data[code].items()):
            # the decimal separator of the language, so German Excel reads 6,5 as a number (I18N)
            shown = formats.number_format(round(value, concept.decimals + 1), concept.decimals + 1)
            writer.writerow([day.isoformat(), code, concept.name, shown, label(concept.unit)])
    return out.getvalue()
