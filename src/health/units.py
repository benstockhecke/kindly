"""
How UCUM unit codes are shown to people.

The catalogue stores units as UCUM codes (ADR-0015): exact and machine
readable, but "ug/dL", "10*3/uL" or "{ratio}" are not what a lab report says.
Stored values and form values always stay UCUM; only the display changes.
"""

from __future__ import annotations

from django.utils import formats

_LABELS = {
    "1": "",  # dimensionless counts
    "{ratio}": "",
    "{score}": "",
    "10*3/uL": "10³/µL",
    "10*9/L": "10⁹/L",
    "/uL": "/µL",
    "MJ/m2": "MJ/m²",
    "cm[H2O]": "cmH₂O",
    "m[IU]/L": "mIU/L",
    "u[IU]/mL": "µIU/mL",
    "ug/L": "µg/L",
    "ug/dL": "µg/dL",
    "umol/L": "µmol/L",
    "mm[Hg]": "mmHg",
    "Cel": "°C",
    "/d": "",  # steps: the name says what is counted ("Steps"), "/d" puzzled people (ADR-0071)
}


def label(code: str | None) -> str:
    """The unit as people read it; unknown codes are shown unchanged."""
    if not code:
        return ""
    if code == "mL/min/{1.73_m2}":
        return f"mL/min/{formats.number_format(1.73, 2)} m²"
    return _LABELS.get(code, code)


# Durations are shown as people say them (request, 2026-12-08: "sleep need 450 min" was no time):
# below an hour in minutes, from an hour on in hours and minutes. The stored value keeps its unit.
DURATION_UNITS = {"min": 1, "h": 60}
# Times of day stored as hours since midnight: shown as a clock time, never as a duration.
CLOCK_CODES = frozenset({"kindly:weather.sunrise", "kindly:weather.sunset"})


def is_duration(unit: str | None, code: str | None = None) -> bool:
    return unit in DURATION_UNITS and code not in CLOCK_CODES


def minutes_text(minutes: float, decimals: int = 0, sign: bool = False) -> str:
    """45 -> "45 min", 450 -> "7 h 30 min", 420 -> "7 h", -90 -> "−1 h 30 min"."""
    from django.utils.translation import gettext as _

    lead = "−" if minutes < 0 else ("+" if sign and minutes > 0 else "")
    size = abs(minutes)
    if round(size) < 60:
        number = formats.number_format(round(size, decimals), decimals)
        return lead + _("%(m)s min") % {"m": number}
    h, m = divmod(round(size), 60)
    return lead + (_("%(h)s h %(m)s min") % {"h": h, "m": m} if m else _("%(h)s h") % {"h": h})


def clock_text(hours: float) -> str:
    total = round(hours * 60) % 1440
    return f"{total // 60}:{total % 60:02d}"


def amount(value: float, unit: str | None, decimals: int = 1, *, code: str | None = None, sign: bool = False) -> str:
    """The value with its unit as people read it: durations in hours and minutes, times of day as a clock time."""
    if code in CLOCK_CODES and not sign:
        return clock_text(value)
    if is_duration(unit, code):
        minutes = value * DURATION_UNITS[unit]
        # a small amount (a slope, a short nap) keeps a decimal of a minute where the value has one
        return minutes_text(minutes, 1 if abs(minutes) < 10 and decimals else 0, sign)
    text = f"{formats.number_format(round(value, decimals), decimals, force_grouping=True)} {label(unit)}".strip()
    return ("+" + text) if sign and value > 0 else text


def shown_unit(unit: str | None, code: str | None = None) -> str:
    """The unit written after a number, empty where ``amount`` carries it (durations, clock times)."""
    return "" if is_duration(unit, code) or code in CLOCK_CODES else label(unit)
