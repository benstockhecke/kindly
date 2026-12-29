"""Use of a day (Zielgruppen Z10, ADR-0132): {"day": …, "used": 0 | 1} -> ``kindly:recovery.used``."""

from __future__ import annotations

from datetime import date

from health.manual import SOURCE
from health.mapping import Obs, Result, mapper
from health.models import Provenance

DATA_TYPE = "recovery_day"
USED = "kindly:recovery.used"


@mapper(SOURCE, DATA_TYPE, 1)
def recovery_day(payload, record):
    try:
        day = date.fromisoformat(payload.get("day") or "")
    except ValueError:
        return Result(Provenance.SELF)
    if payload.get("used") not in (0, 1):
        return Result(Provenance.SELF)
    return Result(Provenance.SELF, observations=[Obs(USED, payload["used"], day)])
