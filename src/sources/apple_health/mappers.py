"""
Apple Health export -> kindly's values (ADR-0159). A record holds one day of one data type, each value per source
of Apple Health. Sources overlap (iPhone and Watch count the same steps), so a sum takes the source with the most,
as the Health app shows one source, never the sum of both; a mean is the mean over all measurements; a last value
the latest; sleep the source with the most sleep.
"""

from __future__ import annotations

from datetime import date

from health.mapping import Obs, Result
from health.models import Provenance

CONCEPTS = {
    "steps": "loinc:41950-7",
    "active_kcal": "kindly:energy.active",
    "resting_hr": "loinc:40443-4",
    "spo2": "kindly:spo2.avg",
    "respiration": "kindly:respiration.avg",
    "vo2max": "kindly:vo2max",
    "systolic": "loinc:8480-6",
    "diastolic": "loinc:8462-4",
    "weight": "loinc:29463-7",
    "body_fat": "loinc:41982-0",
    "water_ml": "kindly:hydration.intake",
    "energy_kcal": "kindly:nutrition.energy",
}
SLEEP, DEEP, REM, LIGHT, AWAKE = (
    "loinc:93832-4",
    "kindly:sleep.deep",
    "kindly:sleep.rem",
    "kindly:sleep.light",
    "kindly:sleep.awake",
)
DURATION, ENERGY = "kindly:training.duration", "kindly:training.energy"


def _day(payload) -> date | None:
    try:
        return date.fromisoformat(payload.get("day") or "")
    except (TypeError, ValueError):
        return None


def _num(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def summed(by_source: dict) -> float | None:
    """One value of the day from the sources: the largest sum, the mean of all, or the latest."""
    sums = [_num(s.get("sum")) for s in by_source.values() if _num(s.get("sum")) is not None]
    if sums:
        return max(sums)
    total = sum(_num(s.get("total")) or 0 for s in by_source.values())
    count = sum(_num(s.get("n")) or 0 for s in by_source.values())
    if count:
        return total / count
    lasts = [(s.get("at", ""), _num(s.get("last"))) for s in by_source.values() if _num(s.get("last")) is not None]
    return max(lasts)[1] if lasts else None


def _values(payload, record=None) -> Result:
    day = _day(payload)
    found = Result(Provenance.WEARABLE)
    if day is None:
        return found
    for key, by_source in (payload.get("values") or {}).items():
        if key in CONCEPTS and isinstance(by_source, dict):
            value = summed({k: v for k, v in by_source.items() if isinstance(v, dict)})
            if value is not None:
                found.observations.append(Obs(CONCEPTS[key], round(value, 2), day))
    return found


def _sleep(payload, record=None) -> Result:
    day = _day(payload)
    found = Result(Provenance.WEARABLE)
    stages = (payload.get("values") or {}).get("stages") or {}
    nights = [s for s in stages.values() if isinstance(s, dict)]
    if day is None or not nights:
        return found

    def asleep(s):
        return sum(_num(s.get(k)) or 0 for k in ("asleep", "core", "deep", "rem"))

    night = max(nights, key=asleep)  # the source with the most sleep (the Watch rather than the iPhone)
    if asleep(night) <= 0:
        return found
    found.observations.append(Obs(SLEEP, round(asleep(night) / 60, 2), day))
    for key, concept in (("deep", DEEP), ("rem", REM), ("core", LIGHT), ("awake", AWAKE)):
        if _num(night.get(key)):
            found.observations.append(Obs(concept, round(night[key]), day))
    return found


def _workouts(payload, record=None) -> Result:
    day = _day(payload)
    found = Result(Provenance.WEARABLE)
    sessions = [s for s in ((payload.get("values") or {}).get("training") or {}).values() if isinstance(s, dict)]
    if day is None or not sessions:
        return found
    best = max(sessions, key=lambda s: _num(s.get("minutes")) or 0)
    if _num(best.get("minutes")):
        found.observations.append(Obs(DURATION, round(best["minutes"]), day))
    if _num(best.get("kcal")):
        found.observations.append(Obs(ENERGY, round(best["kcal"]), day))
    return found


def _register():
    from health.mapping import mapper

    for data_type in ("activity", "vitals", "body", "nutrition"):
        mapper("apple_health", data_type, 1)(_values)
    mapper("apple_health", "sleep", 1)(_sleep)
    mapper("apple_health", "workouts", 1)(_workouts)


_register()
