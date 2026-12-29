"""
The shift of a day (Zielgruppen Z9, ADR-0131): a raw record of the source "kindly", one per day,
{"day": "2026-12-09", "shift": "early" | "late" | "night" | "off"}. It becomes ``kindly:shift.kind``
(0 off, 1 early, 2 late, 3 night): a category, used as context, never as a value of its own.
"""

from __future__ import annotations

from datetime import date

from django.utils.translation import pgettext_lazy

from health.manual import SOURCE
from health.mapping import Obs, Result, mapper
from health.models import Provenance

DATA_TYPE = "shift_day"
KIND = "kindly:shift.kind"
SHIFTS = {
    "off": (0, pgettext_lazy("shift", "off")),
    "early": (1, pgettext_lazy("shift", "early")),
    "late": (2, pgettext_lazy("shift", "late")),
    "night": (3, pgettext_lazy("shift", "night")),
}
BY_NUMBER = {n: key for key, (n, _label) in SHIFTS.items()}
# A rotation as letters (German and English): F/E early, S/L late, N night, - or X off.
LETTERS = {"F": "early", "E": "early", "S": "late", "L": "late", "N": "night", "-": "off", "X": "off", "O": "off"}
# Words in calendar titles that name a shift.
WORDS = (
    ("night", ("nacht", "night")),
    ("early", ("früh", "frueh", "early", "morning")),
    ("late", ("spät", "spaet", "late", "evening")),
    ("off", ("frei", "off")),
)


@mapper(SOURCE, DATA_TYPE, 1)
def shift_day(payload, record):
    try:
        day = date.fromisoformat(payload.get("day") or "")
    except ValueError:
        return Result(Provenance.SELF)
    if payload.get("shift") not in SHIFTS:
        return Result(Provenance.SELF)
    return Result(Provenance.SELF, observations=[Obs(KIND, SHIFTS[payload["shift"]][0], day)])
