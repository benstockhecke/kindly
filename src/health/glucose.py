"""
Glucose of a day from a sensor (Zielgruppen Z11, ADR-0133), the same for every source (Dexcom, LibreView):
a record {"day", "unit": "mg/dL", "values": [["HH:MM", value]]} becomes the day's mean, lowest and highest value.
The time in the person's own target range is computed when shown, from the values of the day, because the
range is the person's (or their doctor's) and can change.
"""

from __future__ import annotations

from datetime import date
from statistics import mean

from .mapping import Obs, Result
from .models import Provenance

MEAN, LOW, HIGH = "kindly:glucose.mean", "kindly:glucose.min", "kindly:glucose.max"


def values(payload: dict) -> list[float]:
    found = []
    for item in payload.get("values") or []:
        if (
            isinstance(item, (list, tuple))
            and len(item) == 2
            and isinstance(item[1], (int, float))
            and not isinstance(item[1], bool)
            and 20 <= item[1] <= 600
        ):
            found.append(float(item[1]))
    return found


def day_result(payload: dict) -> Result:
    try:
        day = date.fromisoformat(payload.get("day") or "")
    except ValueError:
        return Result(Provenance.MEDICAL_DEVICE)
    found = values(payload)
    if not found:
        return Result(Provenance.MEDICAL_DEVICE)
    return Result(
        Provenance.MEDICAL_DEVICE,
        observations=[Obs(MEAN, round(mean(found), 1), day), Obs(LOW, min(found), day), Obs(HIGH, max(found), day)],
    )
