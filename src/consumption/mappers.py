"""
The drinks of a day (Zielgruppen Z2, ADR-0124): a raw record of the source "kindly", one per day,

    {"day": "2026-12-09", "beer": 1, "wine": 2, "sparkling": 0, "spirits": 0}

as counts of standard glasses. They become the grams of alcohol of the day and the number of standard drinks
(10 g each). A day entered as "none" ({"day": …, "none": true}) is a day with 0 g, not a day without entry.
"""

from __future__ import annotations

from datetime import date

from django.utils.translation import gettext_lazy as _

from health.manual import SOURCE
from health.mapping import Obs, Result, mapper, number
from health.models import Provenance

DATA_TYPE = "drinks_day"
GRAMS, DRINKS = "kindly:alcohol.grams", "kindly:alcohol.drinks"
STANDARD_DRINK = 10.0  # grams of alcohol in a standard drink (as the German counselling services count)
# A glass as usually served: (name, volume, alcohol by volume) -> grams = ml * vol% * 0.8 g/ml
GLASSES = {
    "beer": (_("Beer"), _("0.5 l, 5 %"), 500 * 0.05 * 0.8),  # 20 g
    "wine": (_("Wine"), _("0.2 l, 12 %"), 200 * 0.12 * 0.8),  # 19.2 g
    "sparkling": (_("Sparkling wine"), _("0.1 l, 11 %"), 100 * 0.11 * 0.8),  # 8.8 g
    "spirits": (_("Spirits"), _("4 cl, 40 %"), 40 * 0.40 * 0.8),  # 12.8 g
}
MAX_GLASSES = 30


def grams(payload: dict) -> float:
    total = 0.0
    for key, (_name, _size, per_glass) in GLASSES.items():
        count = number(payload.get(key))
        if count is not None and 0 <= count <= MAX_GLASSES:
            total += count * per_glass
    return round(total, 1)


@mapper(SOURCE, DATA_TYPE, 1)
def drinks_day(payload, record):
    try:
        day = date.fromisoformat(payload.get("day") or "")
    except ValueError:
        return Result(Provenance.SELF)
    if not payload.get("none") and not any(number(payload.get(k)) for k in GLASSES):
        return Result(Provenance.SELF)
    total = 0.0 if payload.get("none") else grams(payload)
    return Result(
        Provenance.SELF, observations=[Obs(GRAMS, total, day), Obs(DRINKS, round(total / STANDARD_DRINK, 1), day)]
    )


# Smoke-free (Zielgruppen Z8, ADR-0130): one record per day, {"day": …, "craving": 0-10, "cigarettes": n,
# "stop": true on the stop day}. The stop day becomes a marker value, so the latest one is the stop date.
SMOKING_TYPE = "smoking_day"
CRAVING, CIGARETTES, STOP = "kindly:smoking.craving", "kindly:smoking.cigarettes", "kindly:smoking.stop"


@mapper(SOURCE, SMOKING_TYPE, 1)
def smoking_day(payload, record):
    try:
        day = date.fromisoformat(payload.get("day") or "")
    except ValueError:
        return Result(Provenance.SELF)
    observations = []
    craving, cigarettes = number(payload.get("craving")), number(payload.get("cigarettes"))
    if craving is not None and 0 <= craving <= 10:
        observations.append(Obs(CRAVING, craving, day))
    if cigarettes is not None and 0 <= cigarettes <= 100:
        observations.append(Obs(CIGARETTES, cigarettes, day))
    if payload.get("stop"):
        observations.append(Obs(STOP, 1, day))
    return Result(Provenance.SELF, observations=observations)
