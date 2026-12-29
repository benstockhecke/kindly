"""
fddb in the common model (ADR-0038): the day's totals of the food diary
as values of the area nutrition. The single entries stay in the raw data.
"""

from __future__ import annotations

from health.mapping import Result, add, day_of, mapper, number
from health.models import Provenance

TOTALS = {
    "kcal": "kindly:nutrition.energy",
    "fat": "kindly:nutrition.fat",
    "carbs": "kindly:nutrition.carbs",
    "sugar": "kindly:nutrition.sugar",
    "protein": "kindly:nutrition.protein",
    "fibre": "kindly:nutrition.fibre",
    "alcohol": "kindly:nutrition.alcohol",
    "salt": "kindly:nutrition.salt",
}


@mapper("fddb", "diary", 1)
def fddb_diary(payload, record):
    day = day_of(payload.get("day"))
    obs = []
    totals = payload.get("totals") if isinstance(payload.get("totals"), dict) else {}
    if day is not None and payload.get("entries"):
        for key, concept in TOTALS.items():
            add(obs, concept, number(totals.get(key)), day)
    # computed by fddb's food database from what the person entered
    return Result(Provenance.APP, observations=obs)
