"""The mapper of the intake records (DA-13, ADR-0117): see meds/intake.py."""

from __future__ import annotations

from datetime import date

from health.mapping import Obs, Result, mapper, number
from health.models import Provenance

from .intake import DATA_TYPE


@mapper("kindly", DATA_TYPE, 1)
def intake(payload, record):
    try:
        day = date.fromisoformat(payload.get("day") or "")
    except ValueError:
        return Result(Provenance.SELF)
    detail = {"medication": str(payload.get("medication") or "")}
    kind = payload.get("kind")
    if kind in ("taken", "skipped"):
        return Result(
            Provenance.SELF,
            observations=[
                Obs(
                    "kindly:med.taken",
                    1 if kind == "taken" else 0,
                    day,
                    detail={**detail, "slot": payload.get("slot", "")},
                )
            ],
        )
    strength = number(payload.get("strength"))
    if kind == "effect" and strength is not None:
        return Result(Provenance.SELF, observations=[Obs("kindly:med.effect_strength", strength, day, detail=detail)])
    return Result(Provenance.SELF)
