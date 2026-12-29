"""
The headache diary of a day (Zielgruppen Z3, ADR-0125): a raw record of the source "kindly", one per day,

    {"day": "2026-12-09", "attacks": [{"start": "07:30", "hours": 6, "strength": 7, "kind": "migraine",
      "symptoms": ["nausea", "light"], "med": "<uid of an as-needed medication>" | "other" | "", "effect": 0-3}]}

It becomes the day's values: number of attacks, strongest attack, hours, and whether acute medication was taken.
A day noted as free of headache ({"day": …, "attacks": [], "free": true}) becomes 0 attacks and no acute medication:
an explicit zero, so that the analyses can tell "no headache" from "nothing noted" (ADR-0165).
"""

from __future__ import annotations

from datetime import date

from django.utils.translation import gettext_lazy as _
from django.utils.translation import pgettext_lazy

from health.manual import SOURCE
from health.mapping import Obs, Result, mapper, number
from health.models import Provenance

DATA_TYPE = "headache_day"
ATTACKS, STRENGTH, HOURS, ACUTE = (
    "kindly:headache.attacks",
    "kindly:headache.strength",
    "kindly:headache.hours",
    "kindly:headache.acute",
)
# The kind as the person calls it, not a diagnosis.
KINDS = {"migraine": _("Migraine"), "tension": _("Pressing, like a band"), "other": _("Other"), "unsure": _("Not sure")}
SYMPTOMS = {
    "nausea": _("Nausea"),
    "vomiting": _("Vomiting"),
    "light": _("Sensitive to light"),
    "noise": _("Sensitive to noise"),
    "aura": _("Aura (seeing or feeling things before)"),
    "worse_moving": _("Worse when moving"),
}
EFFECTS = {
    0: pgettext_lazy("effect", "not at all"),
    1: pgettext_lazy("effect", "a little"),
    2: pgettext_lazy("effect", "clearly"),
    3: pgettext_lazy("effect", "it went away"),
}
MAX_ATTACKS = 6


def attacks(payload: dict) -> list[dict]:
    found = []
    for a in (payload.get("attacks") or [])[:MAX_ATTACKS]:
        strength, hours = number(a.get("strength")), number(a.get("hours"))
        if strength is None or not 0 <= strength <= 10:
            continue
        found.append({**a, "strength": strength, "hours": hours if hours is not None and 0 <= hours <= 72 else None})
    return found


@mapper(SOURCE, DATA_TYPE, 2)
def headache_day(payload, record):
    try:
        day = date.fromisoformat(payload.get("day") or "")
    except ValueError:
        return Result(Provenance.SELF)
    found = attacks(payload)
    if not found:
        if payload.get("free"):
            return Result(Provenance.SELF, observations=[Obs(ATTACKS, 0, day), Obs(ACUTE, 0, day)])
        return Result(Provenance.SELF)
    observations = [
        Obs(ATTACKS, len(found), day),
        Obs(STRENGTH, max(a["strength"] for a in found), day),
        Obs(ACUTE, 1 if any(a.get("med") for a in found) else 0, day),
    ]
    hours = [a["hours"] for a in found if a["hours"] is not None]
    if hours:
        observations.append(Obs(HOURS, sum(hours), day))
    return Result(Provenance.SELF, observations=observations)
