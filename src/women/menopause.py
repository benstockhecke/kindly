"""
Menopause (ADR-0062): what kindly shows from the person's own entries.

Only facts from the entries and plain comparisons of the person's own days,
never a statement about a condition or a treatment (see the ADR): the last
bleeding as a date, days with a possible trigger against days without,
the weeks before a medication against the weeks since, strength-training
days, blood pressure and cholesterol as they were measured.
"""

from __future__ import annotations

from datetime import date, timedelta
from statistics import mean

from django.utils.translation import gettext_lazy as _

from health.models import Concept, Episode, Observation

from .service import _records

HOT_FLUSHES = "kindly:women.hot_flushes"
NIGHT_SWEATS = "kindly:women.night_sweats"
SEVERITY = "kindly:women.hot_flush_severity"
BOTHER = "kindly:women.hot_flush_bother"
BLEEDING = "kindly:women.bleeding"
SLEEP = "loinc:93832-4"
SYSTOLIC, DIASTOLIC = "loinc:8480-6", "loinc:8462-4"
CHOLESTEROL = ("loinc:13457-7", "loinc:2089-1", "loinc:2093-3", "loinc:2085-9")  # LDL first

# Possible triggers people often name; whether they matter differs from woman
# to woman, so kindly only compares the person's own days.
TRIGGERS = {
    "alcohol": _("Alcohol"),
    "coffee": _("Coffee"),
    "spicy": _("Spicy food"),
    "stress": _("Stress"),
    "heat": _("Heat, warm room"),
}
MIN_DAYS = 5  # each side of a comparison
TRIGGER_WINDOW = 90
MED_BEFORE = 28  # days before a medication was started
MED_SINCE = 90  # at most this many days since
STRENGTH_WEEKS = 4


def last_bleeding(subject_id, today: date) -> date | None:
    """The last day with any bleeding, spotting included (five years back)."""
    return (
        Observation.objects.filter(
            subject_id=subject_id,
            concept_id=BLEEDING,
            value__gte=1,
            day__gte=today - timedelta(days=5 * 365),
            day__lte=today,
        )
        .order_by("-day")
        .values_list("day", flat=True)
        .first()
    )


def months_since(day: date, today: date) -> int:
    return (today.year - day.year) * 12 + today.month - day.month - (1 if today.day < day.day else 0)


def _entries(subject_id, start: date, end: date) -> list[dict]:
    return [
        r.payload
        for r in _records(subject_id).filter(
            source_key__gte=f"women-{start.isoformat()}", source_key__lte=f"women-{end.isoformat()}"
        )
    ]


def triggers(subject_id, today: date) -> list[dict]:
    """Hot flushes on days with a ticked trigger against days without, over
    the days with a count of hot flushes. Shown once both sides have enough
    days; it shows only that things came together, not that one caused the
    other."""
    days = [
        e
        for e in _entries(subject_id, today - timedelta(days=TRIGGER_WINDOW - 1), today)
        if isinstance(e.get("hot_flushes"), (int, float))
    ]
    found = []
    for key, label in TRIGGERS.items():
        with_it = [e["hot_flushes"] for e in days if key in (e.get("triggers") or [])]
        without = [e["hot_flushes"] for e in days if key not in (e.get("triggers") or [])]
        if len(with_it) >= MIN_DAYS and len(without) >= MIN_DAYS:
            found.append(
                {
                    "key": key,
                    "label": label,
                    "with": round(mean(with_it), 1),
                    "n_with": len(with_it),
                    "without": round(mean(without), 1),
                    "n_without": len(without),
                }
            )
    return found


def symptom_counts(subject_id, start: date, end: date) -> list[tuple]:
    """The menopause complaints ticked in the period, most frequent first:
    (label, days)."""
    from .service import MENOPAUSE_SYMPTOMS
    from .views import SYMPTOM_LABELS

    counts: dict = {}
    for e in _entries(subject_id, start, end):
        for key in set(e.get("symptoms") or []):
            if key in MENOPAUSE_SYMPTOMS:
                counts[key] = counts.get(key, 0) + 1
    return [(SYMPTOM_LABELS[k], n) for k, n in sorted(counts.items(), key=lambda kv: -kv[1])]


def trigger_counts(subject_id, start: date, end: date) -> list[tuple]:
    counts: dict = {}
    for e in _entries(subject_id, start, end):
        for key in e.get("triggers") or []:
            if key in TRIGGERS:
                counts[key] = counts.get(key, 0) + 1
    return [(TRIGGERS[k], n) for k, n in sorted(counts.items(), key=lambda kv: -kv[1])]


def _daily(subject_id, code, start: date, end: date) -> dict:
    from goals.service import daily

    return daily(subject_id, code, start, end)


def since_medication(subject_id, today: date) -> list[dict]:
    """For each medication started in the last months: hot flushes and night
    sweats in the four weeks before against the time since. A look at the
    person's own course, for the conversation with the doctor."""
    from goals.service import compare, verdict
    from meds.models import Medication
    from meds.service import label

    found = []
    meds = Medication.objects.filter(
        subject_id=subject_id,
        start__isnull=False,
        start__gte=today - timedelta(days=MED_SINCE + 60),
        start__lte=today - timedelta(days=7),
    )
    for med in meds.order_by("-start"):
        end = min(today, med.start + timedelta(days=MED_SINCE - 1), med.end or today)
        rows = []
        for code in (HOT_FLUSHES, NIGHT_SWEATS):
            values = _daily(subject_id, code, med.start - timedelta(days=MED_BEFORE), end)
            before = [v for d, v in sorted(values.items()) if d < med.start]
            since = [v for d, v in sorted(values.items()) if d >= med.start]
            result = compare(before, since)
            if result:
                rows.append(
                    {"concept": Concept.objects.filter(code=code).first(), "result": result, "verdict": verdict(result)}
                )
        if rows:
            found.append({"name": label(med), "start": med.start, "rows": rows})
    return found


def strength_days(subject_id, today: date) -> float | None:
    """Days with strength training per week, over the last four weeks."""
    start = today - timedelta(days=7 * STRENGTH_WEEKS - 1)
    episodes = Episode.objects.filter(
        subject_id=subject_id, kind_id="kindly:episode.training", day__gte=start, day__lte=today
    )
    if not episodes.exists():
        return None
    days = set(episodes.filter(detail__activity="strength_training").values_list("day", flat=True))
    return round(len(days) / STRENGTH_WEEKS, 1)


def heart_and_bones(subject_id, today: date) -> dict:
    result = {"strength": strength_days(subject_id, today)}
    start = today - timedelta(days=29)
    pressure = {
        code: list(
            Observation.objects.filter(subject_id=subject_id, concept_id=code, day__gte=start).values_list(
                "value", flat=True
            )
        )
        for code in (SYSTOLIC, DIASTOLIC)
    }
    if pressure[SYSTOLIC] and pressure[DIASTOLIC]:
        result["pressure"] = {
            "systolic": round(mean(pressure[SYSTOLIC])),
            "diastolic": round(mean(pressure[DIASTOLIC])),
            "n": len(pressure[SYSTOLIC]),
        }
    lab = []
    concepts = Concept.objects.in_bulk(list(CHOLESTEROL))
    shown_ldl = False
    for code in CHOLESTEROL:
        row = (
            Observation.objects.filter(subject_id=subject_id, concept_id=code)
            .order_by("-day")
            .values("day", "value")
            .first()
        )
        if row is None or code not in concepts or (code == "loinc:2089-1" and shown_ldl):
            continue
        shown_ldl = shown_ldl or code in ("loinc:13457-7", "loinc:2089-1")
        lab.append(
            {
                "name": concepts[code].name,
                "unit": concepts[code].unit,
                "value": round(row["value"], concepts[code].decimals),
                "day": row["day"],
            }
        )
    result["lab"] = lab
    return result


def report(subject_id, start: date, end: date) -> dict | None:
    """The menopause part of the report for an appointment (ADR-0052)."""
    length = (end - start).days + 1
    flushes = _daily(subject_id, HOT_FLUSHES, start, end)
    sweats = _daily(subject_id, NIGHT_SWEATS, start, end)
    bleeding = _daily(subject_id, BLEEDING, start, end)
    symptoms = symptom_counts(subject_id, start, end)
    if not flushes and not sweats and not bleeding and not symptoms:
        return None
    result = {"days": length}
    if flushes:
        before = _daily(subject_id, HOT_FLUSHES, start - timedelta(days=length), start - timedelta(days=1))
        result["flushes"] = {
            "mean": round(mean(flushes.values()), 1),
            "days": len(flushes),
            "high": round(max(flushes.values())),
            "before": round(mean(before.values()), 1) if before else None,
        }
    severity = _daily(subject_id, SEVERITY, start, end)
    if severity:
        result["strong_days"] = sum(1 for v in severity.values() if v >= 3)
        result["severity_days"] = len(severity)
    bother = _daily(subject_id, BOTHER, start, end)
    if bother:
        result["bother"] = round(mean(bother.values()), 1)
    if sweats:
        sweaty = {d for d, v in sweats.items() if v >= 1}
        result["sweats"] = {"nights": len(sweaty), "of": len(sweats)}
        sleep = _daily(subject_id, SLEEP, start, end)
        with_s = [v for d, v in sleep.items() if d in sweaty]
        without = [v for d, v in sleep.items() if d in sweats and d not in sweaty]
        if len(with_s) >= 3 and len(without) >= 3:
            result["sleep"] = {"with": round(mean(with_s), 1), "without": round(mean(without), 1)}
    result["bleeding_days"] = sum(1 for v in bleeding.values() if v >= 1)
    result["last_bleeding"] = last_bleeding(subject_id, end)
    result["triggers"] = trigger_counts(subject_id, start, end)
    result["symptoms"] = symptoms
    return result
