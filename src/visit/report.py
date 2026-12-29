"""
The report for an appointment (ADR-0052): one printable page with what a
doctor or therapist usually asks for. The chosen period against the one
before; medications; latest laboratory values; questionnaires; a CPAP
usage report when there are CPAP values; the person's own questions.
Only the person's own data, never someone else's.
"""

from __future__ import annotations

from datetime import date, timedelta
from statistics import mean, median

from core.numbers import shown
from health.models import Concept, Observation
from health.series import per_day
from health.units import amount, is_duration

VALUES = (
    "loinc:29463-7",
    "loinc:8480-6",
    "loinc:8462-4",
    "loinc:40443-4",
    "kindly:hrv.night_rmssd",
    "loinc:93832-4",
    "loinc:41950-7",
    "loinc:2339-0",
    "kindly:mind.mood",
    "kindly:mind.energy",
    "kindly:mind.tension",
)
ALL_MEASURED = {"loinc:8480-6", "loinc:8462-4", "loinc:2339-0", "loinc:8310-5"}  # several a day: all count
CPAP_USAGE, CPAP_AHI, CPAP_LEAK, CPAP_PRESSURE = (
    "kindly:cpap.usage",
    "kindly:cpap.ahi",
    "kindly:cpap.leak95",
    "kindly:cpap.pressure95",
)
COMPLIANT_MINUTES = 240  # 4 hours a night, the usual criterion of use

from django.utils.translation import gettext_lazy as _  # noqa: E402

# Questions many women want to ask about the menopause (ADR-0062): offered to
# take over into "My questions", never added on their own.
MENOPAUSE_QUESTIONS = {
    "options": _("Which treatments are there for my complaints, with and without hormones?"),
    "hormones": _("What speaks for or against hormone therapy in my case?"),
    "checks": _("Should my blood pressure, cholesterol or bone density be checked?"),
    "dryness": _("Vaginal dryness or trouble passing water: what can help?"),
    "mood": _("My mood and my sleep have changed: what could be behind it, and what helps?"),
}


def _daily(subject_id, codes, start: date, end: date) -> dict:
    rows = list(
        Observation.objects.filter(
            subject_id=subject_id, concept_id__in=list(codes), day__gte=start, day__lte=end
        ).values("concept_id", "day", "value", "source", "provenance")
    )
    chosen = {
        c: {d: v for d, (v, _s) in days.items()}
        for c, days in per_day([r for r in rows if r["concept_id"] not in ALL_MEASURED]).items()
    }
    for r in rows:
        if r["concept_id"] in ALL_MEASURED:
            chosen.setdefault(r["concept_id"], {}).setdefault(r["day"], []).append(r["value"])
    return {c: {d: (mean(v) if isinstance(v, list) else v) for d, v in days.items()} for c, days in chosen.items()}


def values(subject_id, start: date, end: date, codes: tuple = VALUES) -> list[dict]:
    codes = codes or VALUES
    length = (end - start).days + 1
    before_start = start - timedelta(days=length)
    now = _daily(subject_id, codes, start, end)
    before = _daily(subject_id, codes, before_start, start - timedelta(days=1))
    concepts = Concept.objects.in_bulk(list(codes))
    found = []
    for code in codes:
        days = now.get(code)
        if not days or code not in concepts:
            continue
        concept = concepts[code]
        last_day = max(days)
        d = concept.decimals  # numbers as kindly shows them: "5.107", not "5107,0" (DR-16)

        def show(v, concept=concept, d=d):  # durations as "6 h 54 min" (2026-12-08)
            return (
                amount(v, concept.unit, d, code=concept.code)
                if is_duration(concept.unit, concept.code)
                else shown(v, d)
            )

        row = {
            "name": concept.name,
            "unit": concept.unit,
            "concept": concept,
            "mean": show(mean(days.values())),
            "days": len(days),
            "last": show(days[last_day]),
            "last_day": last_day,
            "low": show(min(days.values())),
            "high": show(max(days.values())),
        }
        if before.get(code):
            row["before"] = show(mean(before[code].values()))
        found.append(row)
    return found


def cpap(subject_id, start: date, end: date) -> dict | None:
    daily = _daily(subject_id, (CPAP_USAGE, CPAP_AHI, CPAP_LEAK, CPAP_PRESSURE), start, end)
    usage = daily.get(CPAP_USAGE)
    if not usage:
        return None
    nights = (end - start).days + 1
    used = [m for m in usage.values() if m > 0]
    result = {
        "nights": nights,
        "used": len(used),
        "compliant": sum(1 for m in used if m >= COMPLIANT_MINUTES),
        "hours": round(mean(used) / 60, 1) if used else 0,
    }
    result["percent"] = round(100 * result["compliant"] / nights)
    for key, code, digits in (("ahi", CPAP_AHI, 1), ("leak", CPAP_LEAK, 2), ("pressure", CPAP_PRESSURE, 1)):
        if daily.get(code):
            result[key] = round(mean(daily[code].values()) if key == "ahi" else median(daily[code].values()), digits)
    return result


def lab(subject_id, columns: int = 3) -> dict | None:
    from health.labtable import table

    return table(subject_id, columns)


def questionnaires(subject_id, start: date, only: tuple = ()) -> list[dict]:
    from questionnaires.instruments import INSTRUMENTS, say
    from questionnaires.service import history

    found = []
    for instrument in INSTRUMENTS.values():
        if only and instrument.key not in only:
            continue
        rows = history(subject_id, instrument.key, limit=6)
        if rows:
            found.append(
                {
                    "name": instrument.name,
                    "title": say(instrument.title),
                    "rows": rows,
                    "in_period": [r for r in rows if r["day"] >= start],
                }
            )
    return found
