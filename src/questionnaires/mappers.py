"""
Mappers of the questionnaires (ADR-0050). A filled questionnaire becomes
raw records of the source "kindly":

* in its area ("q_mind", "q_women"): only the sum score and subscales,
  ``{"instrument", "version", "at", "tz", "total", "subscales": {concept: n}}``;
* "q_items": every single answer, in no area, so never shared;
* "q_urges": the answer to a self-harm item, shared only with "urges".

So a share of an area shows the score, but nobody can work the self-harm
answer out from the single answers.
"""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from health.manual import SOURCE
from health.mapping import Obs, Result, mapper, number
from health.models import Provenance

from .instruments import INSTRUMENTS, ITEMS, SAFETY_CONCEPT, URGES


def _when(payload):
    try:
        local = datetime.fromisoformat(payload.get("at") or "")
        tz = payload.get("tz") or "Europe/Berlin"
        return local.replace(tzinfo=local.tzinfo or ZoneInfo(tz)), tz
    except (ValueError, KeyError):
        return None, None


def _scores(payload, record):
    instrument = INSTRUMENTS.get(payload.get("instrument"))
    at, tz = _when(payload)
    total = number(payload.get("total"))
    if instrument is None or at is None or total is None or not 0 <= total <= instrument.maximum:
        return Result(Provenance.SELF)
    observations = [Obs(instrument.concept, total, at.date(), start=at, tz=tz)]
    for concept, value in (payload.get("subscales") or {}).items():
        value = number(value)
        if concept in instrument.subscales and value is not None and value >= 0:
            observations.append(Obs(concept, value, at.date(), start=at, tz=tz))
    return Result(Provenance.SELF, observations=observations)


def _safety(payload, record):
    at, tz = _when(payload)
    value = number(payload.get("value"))
    if at is None or value is None or not 0 <= value <= 3:
        return Result(Provenance.SELF)
    return Result(Provenance.SELF, observations=[Obs(SAFETY_CONCEPT, value, at.date(), start=at, tz=tz)])


def _items(payload, record):
    """Single answers: kept, no values."""
    return Result(Provenance.SELF)


mapper(SOURCE, "q_mind", 1)(_scores)
mapper(SOURCE, "q_women", 1)(_scores)
mapper(SOURCE, "q_headache", 1)(_scores)  # HIT-6, MIDAS (ADR-0134)
mapper(SOURCE, "q_focus", 1)(_scores)  # ASRS (ADR-0134)
mapper(SOURCE, URGES, 1)(_safety)
mapper(SOURCE, ITEMS, 1)(_items)
