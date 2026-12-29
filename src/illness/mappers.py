"""
Acute illness (ADR-0164): symptoms in four groups and the phase of being ill, as raw records of the source "kindly".

    illness_day:   {"day": "2026-12-12", "symptoms": {"sore_throat": 2, "runny": 1}, "tests": ["covid_negative"]}
    illness_phase: {"start": "2026-12-10", "end": "2026-12-14" | null, "seen": "2026-12-12"}

A day becomes one value per group that was noted: its strongest symptom (0-3), so that one strong symptom is not
hidden by others. A phase becomes the marker "ill" for each of its days (up to its end or, while open, the last
day noted), which the analyses use to leave those days out of a person's usual range.
"""

from __future__ import annotations

from datetime import date, timedelta

from django.utils.translation import gettext_lazy as _
from django.utils.translation import pgettext_lazy

from health.manual import SOURCE
from health.mapping import Obs, Result, mapper, number
from health.models import Provenance

DAY_TYPE, PHASE_TYPE = "illness_day", "illness_phase"
SICK = "kindly:illness.sick"
MAX_PHASE_DAYS = 60

# The groups and their symptoms (ADR-0164): one symptom belongs to one group only.
GROUPS = {
    "general": (
        _("General"),
        {
            "fever": _("Fever or chills"),
            "exhausted": _("Exhaustion"),
            "aches": _("Aching limbs or headache"),
            "appetite": _("No appetite"),
        },
    ),
    "nose_throat": (
        _("Nose and throat"),
        {
            "runny": _("Runny or blocked nose"),
            "sneezing": _("Sneezing"),
            "sore_throat": _("Sore throat"),
            "hoarse": _("Hoarseness"),
            "smell": _("Smell or taste gone"),
        },
    ),
    "chest": (
        _("Chest and lungs"),
        {
            "cough_dry": _("Dry cough"),
            "cough_wet": _("Cough with phlegm"),
            "breathless": _("Short of breath"),
            "chest_pain": _("Pain when breathing"),
        },
    ),
    "stomach": (
        _("Stomach and bowels"),
        {
            "nausea": _("Nausea"),
            "vomiting": _("Vomiting"),
            "diarrhoea": _("Diarrhoea"),
            "belly": _("Stomach ache"),
        },
    ),
}
GROUP_CODES = {key: f"kindly:illness.{key}" for key in GROUPS}
GROUP_OF = {symptom: group for group, (_name, symptoms) in GROUPS.items() for symptom in symptoms}
SYMPTOM_NAMES = {symptom: name for _group, (_g, found) in GROUPS.items() for symptom, name in found.items()}
LEVELS = {
    0: pgettext_lazy("symptom", "none"),
    1: pgettext_lazy("symptom", "mild"),
    2: pgettext_lazy("symptom", "moderate"),
    3: pgettext_lazy("symptom", "strong"),
}
TESTS = {
    "covid_positive": _("Corona test positive"),
    "covid_negative": _("Corona test negative"),
    "flu_positive": _("Flu test positive"),
    "flu_negative": _("Flu test negative"),
}


def symptoms(payload: dict) -> dict[str, int]:
    """The known symptoms of a day with a level from 0 to 3."""
    found = {}
    for key, value in (payload.get("symptoms") or {}).items():
        level = number(value)
        if key in GROUP_OF and level is not None and 0 <= level <= 3:
            found[key] = int(level)
    return found


def groups(found: dict[str, int]) -> dict[str, int]:
    """{group: its strongest symptom} of the groups noted."""
    result: dict[str, int] = {}
    for key, level in found.items():
        group = GROUP_OF[key]
        result[group] = max(result.get(group, 0), level)
    return result


def _day(value) -> date | None:
    try:
        return date.fromisoformat(value or "")
    except (TypeError, ValueError):
        return None


@mapper(SOURCE, DAY_TYPE, 1)
def illness_day(payload, record):
    day = _day(payload.get("day"))
    if day is None:
        return Result(Provenance.SELF)
    return Result(
        Provenance.SELF,
        observations=[Obs(GROUP_CODES[g], v, day) for g, v in groups(symptoms(payload)).items()],
    )


def phase_days(payload: dict) -> list[date]:
    start = _day(payload.get("start"))
    last = _day(payload.get("end")) or _day(payload.get("seen")) or start
    if start is None or last is None or last < start:
        return []
    return [start + timedelta(days=n) for n in range(min((last - start).days + 1, MAX_PHASE_DAYS))]


@mapper(SOURCE, PHASE_TYPE, 1)
def illness_phase(payload, record):
    return Result(Provenance.SELF, observations=[Obs(SICK, 1, day) for day in phase_days(payload)])
