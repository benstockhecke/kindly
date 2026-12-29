"""
All own entries in one list (request, 2026-12-05: "Meine Einträge" should hold
every manual entry, not only the diary): the raw records of the source
"kindly" and the medications taken, newest first, grouped by day, each with
what it holds and a link to where it was entered.
"""

from __future__ import annotations

from datetime import date, timedelta

from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from core.contributions import journal_rows, journal_texts
from sources.models import RawRecord

from .manual import ACCOUNT, LAB_RESULT, MEASUREMENT, SOURCE

KINDS = {
    "diary": (_("How I feel"), "smile"),
    "values": (_("Measured values"), "heart-pulse"),
    "women": (_("Women's health"), "flower-2"),
    "meds": (_("Medications"), "pill"),
    "questionnaire": (_("Questionnaires"), "clipboard-list"),
    "exercise": (_("Exercises"), "wind"),
    "lab": (_("Laboratory"), "test-tube"),
}
SKIPPED = {"mind_note", "q_items", "q_urges"}  # parts of another entry
WINDOW = 14  # days per page


def kind_of(data_type: str) -> str | None:
    if data_type in SKIPPED:
        return None
    if data_type == "mind_practice":
        return "exercise"
    if data_type.startswith("mind_"):
        return "diary"
    if data_type.startswith("entry_") or data_type == MEASUREMENT:
        return "values"
    if data_type == LAB_RESULT:
        return "lab"
    if data_type == "women_day":
        return "women"
    if data_type.startswith("q_"):
        return "questionnaire"
    return None


def _values(records) -> dict:
    """What each record holds, from its translated values."""
    from .models import Observation
    from .units import shown_unit
    from .views import fmt, short_name

    found: dict = {}
    rows = Observation.objects.filter(raw_record__in=[r.pk for r in records]).select_related("concept")
    for o in rows.order_by("concept__code"):
        unit = shown_unit(o.concept.unit, o.concept.code)
        unit = "" if unit.startswith("{") else unit
        found.setdefault(o.raw_record_id, []).append(
            f"{short_name(o.concept)} {fmt(o.value, o.concept)} {unit}".strip()
        )
    return found


def _link(kind: str, record, day: date) -> str:
    if kind == "diary":
        return reverse("mind:day", args=[day.isoformat()])
    if kind == "exercise":
        return reverse("mind:calm")
    if kind == "values":
        return reverse("health:own")
    if kind == "lab":
        return reverse("health:lab")
    if kind == "women":
        name = (
            "women:menopause" if "hot_flushes" in record.payload or "night_sweats" in record.payload else "women:index"
        )
        return reverse(name) + f"?d={day.isoformat()}"
    if kind == "questionnaire" and record.payload.get("instrument"):
        return reverse("questionnaires:result", args=[record.payload["instrument"]])
    return ""


def _text(kind: str, record, values: list) -> str:
    text = journal_texts.get(kind)  # the module of the entry says it (ADR-0098)
    if text is not None:
        return text(record)
    if kind == "women" and not values:
        return str(_("Complaints noted")) if record.payload.get("symptoms") else str(_("Entry"))
    return " · ".join(values) or str(_("Entry"))


def entries(subject_id, end: date, kind: str | None = None) -> dict:
    """The own entries of the ``WINDOW`` days up to ``end``, by day."""
    start = end - timedelta(days=WINDOW - 1)
    rows = []
    if kind != "meds":
        records = [
            r
            for r in RawRecord.objects.filter(
                subject_id=subject_id,
                source=SOURCE,
                external_account_id=ACCOUNT,
                deleted_at__isnull=True,
                occurred_at__date__gte=start,
                occurred_at__date__lte=end + timedelta(days=1),
            ).order_by("-occurred_at")
            if kind_of(r.data_type) and (kind is None or kind_of(r.data_type) == kind)
        ]
        values = _values(records)
        for r in records:
            k = kind_of(r.data_type)
            at = timezone.localtime(r.occurred_at)
            day = date.fromisoformat(r.payload["day"]) if k == "women" and r.payload.get("day") else at.date()
            if not start <= day <= end:
                continue
            rows.append(
                {
                    "kind": k,
                    "label": KINDS[k][0],
                    "icon": KINDS[k][1],
                    "day": day,
                    "time": None if k == "women" else at.time(),
                    "at": r.occurred_at,
                    "text": _text(k, r, values.get(r.pk, [])),
                    "url": _link(k, r, day),
                }
            )
    for key, more in journal_rows.items():
        if kind in (None, key):
            rows += [
                {"kind": key, "label": KINDS[key][0], "icon": KINDS[key][1], **row}
                for row in more(subject_id, start, end)
            ]
    rows = _merged(rows)
    rows.sort(key=lambda r: (r["day"], r["at"]), reverse=True)
    days: dict = {}
    for row in rows:
        days.setdefault(row["day"], []).append(row)
    return {
        "days": list(days.items()),
        "start": start,
        "end": end,
        "older": start - timedelta(days=1),
        "present": {r["kind"] for r in rows},
    }


def _merged(rows: list) -> list:
    """One line per moment: a diary entry is stored as one record per topic,
    own values as one record per area."""
    merged: dict = {}
    for row in rows:
        key = (row["kind"], row["day"], row["at"]) if row["kind"] in ("diary", "values") else id(row)
        if key in merged:
            merged[key]["parts"].append(row["text"])
        else:
            merged[key] = {**row, "parts": [row["text"]]}
    found = []
    empty = str(_("Entry"))
    for row in merged.values():
        parts = [p for p in row.pop("parts") if p and p != empty]
        row["text"] = " · ".join(parts) if parts else empty
        found.append(row)
    return found
