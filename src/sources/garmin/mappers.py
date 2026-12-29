"""
Garmin in the common model (ADR-0015). Part of the Garmin source module
(ADR-0030). Field names checked against the live interface (names and types only);
not copied on purpose: titles, notes, names, GPS positions.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from health.mapping import Ep, Obs, Result, add, day_of, mapper, number
from health.models import Provenance


def _gmt_text(value) -> datetime | None:
    """Garmin's "2026-11-30 06:30:00" / "2026-11-30T06:30:00.0" in GMT."""
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace(" ", "T")).replace(tzinfo=UTC)
    except ValueError:
        return None


def _gmt_ms(value) -> datetime | None:
    value = number(value)
    return datetime.fromtimestamp(value / 1000, tz=UTC) if value else None


def _section(payload, key) -> dict:
    value = payload.get(key)
    return value if isinstance(value, dict) else {}


def _scale(value, factor):
    value = number(value)
    return None if value is None else value * factor


def _level(value):
    """Garmin's 0–100 scores; negative values mean "not enough data"."""
    value = number(value)
    return value if value is not None and value >= 0 else None


@mapper("garmin", "daily_summaries", 2)
def garmin_daily(payload, record):
    """Version 2: all of the day's numbers (docs/quellen/garmin-begriffe.md);
    goals, texts and categories are left out."""
    day = day_of(payload.get("calendarDate"))
    obs = []
    if day is None:
        return Result(Provenance.WEARABLE)
    movement = _section(payload, "movement")
    steps = movement.get("steps") if isinstance(movement.get("steps"), dict) else {}
    floors = movement.get("floorsAscended") if isinstance(movement.get("floorsAscended"), dict) else {}
    add(obs, "loinc:41950-7", steps.get("value"), day)
    add(obs, "kindly:activity.distance", _scale(steps.get("distanceInMeters"), 1 / 1000), day)
    add(obs, "kindly:activity.floors", floors.get("value"), day)
    heart = _section(payload, "heartRate")
    add(obs, "loinc:40443-4", heart.get("restingValue"), day)
    add(obs, "kindly:hr.day_min", heart.get("minValue"), day)
    add(obs, "kindly:hr.day_max", heart.get("maxValue"), day)
    calories = _section(payload, "calories")
    add(obs, "kindly:energy.active", calories.get("burnedActive"), day)
    add(obs, "kindly:energy.resting", calories.get("burnedResting"), day)
    add(obs, "kindly:energy.total", calories.get("burnedTotal"), day)
    minutes = _section(payload, "intensityMinutes")
    add(obs, "kindly:activity.moderate_minutes", minutes.get("moderate"), day)
    add(obs, "kindly:activity.vigorous_minutes", minutes.get("vigorous"), day)
    stress = _section(payload, "stress")
    add(obs, "kindly:stress.avg", _level(stress.get("avgLevel")), day)
    add(obs, "kindly:stress.max", _level(stress.get("maxLevel")), day)
    if _level(stress.get("avgLevel")) is not None:
        for key, field in (
            ("rest", "restDurationInMillis"),
            ("low", "lowStressDurationInMillis"),
            ("medium", "mediumStressDurationInMillis"),
            ("high", "highStressDurationInMillis"),
            ("activity", "activityDurationInMillis"),
        ):
            add(obs, f"kindly:stress.{key}_minutes", _scale(stress.get(field), 1 / 60000), day)
    battery = _section(payload, "bodyBattery")
    add(obs, "kindly:body_battery.max", _level(battery.get("maxValue")), day)
    add(obs, "kindly:body_battery.min", _level(battery.get("minValue")), day)
    add(obs, "kindly:body_battery.charged", _level(battery.get("chargedValue")), day)
    add(obs, "kindly:body_battery.drained", _level(battery.get("drainedValue")), day)
    breathing = _section(payload, "respiration")
    add(obs, "kindly:respiration.avg", _level(breathing.get("avgValue")), day)
    add(obs, "kindly:respiration.min", _level(breathing.get("minValue")), day)
    add(obs, "kindly:respiration.max", _level(breathing.get("maxValue")), day)
    oxygen = _section(payload, "pulseOx")
    add(obs, "kindly:spo2.avg", _level(oxygen.get("avgValue")), day)
    add(obs, "kindly:spo2.min", _level(oxygen.get("minValue")), day)
    return Result(Provenance.WEARABLE, observations=obs)


@mapper("garmin", "hydration", 1)
def garmin_hydration(payload, record):
    day = day_of(payload.get("calendarDate") or payload.get("date"))
    obs = []
    if day and number(payload.get("valueInML")):
        add(obs, "kindly:hydration.intake", payload["valueInML"], day)
    return Result(Provenance.SELF, observations=obs)  # typed in by the person in Garmin Connect


@mapper("garmin", "sleep", 2)
def garmin_sleep(payload, record):
    """Version 2: also stress, pulse, breathing and oxygen during sleep,
    awakenings, naps and Garmin's sleep need."""
    day = day_of(payload.get("calendarDate"))
    seconds = number(payload.get("sleepTimeSeconds"))
    obs = []
    need = _section(payload, "sleepNeed")
    need_day = day_of(need.get("calendarDate")) or day
    if need_day:
        add(obs, "kindly:sleep.need", need.get("actual"), need_day)
        add(obs, "kindly:sleep.need_baseline", need.get("baseline"), need_day)
    if day is None or not seconds:
        return Result(Provenance.WEARABLE, observations=obs)  # nights without recorded sleep
    start, end = _gmt_ms(payload.get("sleepStartTimestampGMT")), _gmt_ms(payload.get("sleepEndTimestampGMT"))
    night = [Obs("loinc:93832-4", seconds / 3600, day, start=start, end=end)]
    for field, concept in (
        ("deepSleepSeconds", "kindly:sleep.deep"),
        ("lightSleepSeconds", "kindly:sleep.light"),
        ("remSleepSeconds", "kindly:sleep.rem"),
        ("awakeSleepSeconds", "kindly:sleep.awake"),
    ):
        if number(payload.get(field)) is not None:
            night.append(Obs(concept, payload[field] / 60, day, start=start, end=end))
    score = _section(_section(payload, "sleepScores"), "overall").get("value")
    within = {"start": start, "end": end}
    add(night, "kindly:sleep.score", score, day, **within)
    add(night, "kindly:sleep.stress", _level(payload.get("avgSleepStress")), day, **within)
    add(night, "kindly:sleep.hr_avg", payload.get("avgHeartRate"), day, **within)
    add(night, "kindly:sleep.respiration_avg", _level(payload.get("averageRespirationValue")), day, **within)
    add(night, "kindly:sleep.spo2_avg", _level(payload.get("averageSpO2Value")), day, **within)
    add(night, "kindly:sleep.spo2_min", _level(payload.get("lowestSpO2Value")), day, **within)
    add(night, "kindly:sleep.awake_count", payload.get("awakeCount"), day, **within)
    if number(payload.get("napTimeSeconds")):
        add(obs, "kindly:sleep.nap", payload["napTimeSeconds"] / 60, day)
    return Result(
        Provenance.WEARABLE,
        observations=obs,
        episodes=[Ep("kindly:episode.sleep", day, start=start, end=end, observations=night)],
    )


@mapper("garmin", "hrv", 2)
def garmin_hrv(payload, record):
    summary = payload.get("hrvSummary") or {}
    day = day_of(summary.get("calendarDate"))
    obs = []
    if day:
        add(obs, "kindly:hrv.night_rmssd", summary.get("lastNightAvg"), day)
        add(obs, "kindly:hrv.night_5min_high", summary.get("lastNight5MinHigh"), day)
        add(obs, "kindly:hrv.weekly_avg", summary.get("weeklyAvg"), day)
    return Result(Provenance.WEARABLE, observations=obs)


@mapper("garmin", "vo2max", 1)
def garmin_vo2max(payload, record):
    obs = []
    for part in ("generic", "cycling"):
        entry = payload.get(part)
        if isinstance(entry, dict) and day_of(entry.get("calendarDate")):
            value = (
                entry.get("vo2MaxPreciseValue") if number(entry.get("vo2MaxPreciseValue")) else entry.get("vo2MaxValue")
            )
            add(obs, "kindly:vo2max", value, day_of(entry["calendarDate"]), detail={"sport": part})
    return Result(Provenance.ESTIMATE, observations=obs)


@mapper("garmin", "activities", 2)
def garmin_activity(payload, record):
    """Version 2: also load, training effect, heart rate zones, calories,
    elevation and the change of the Body Battery."""
    start = _gmt_text(payload.get("startTimeGMT"))
    if start is None:
        return Result(Provenance.WEARABLE)
    local_day = day_of(payload.get("startTimeLocal")) or start.date()
    seconds = number(payload.get("duration"))
    end = start + timedelta(seconds=seconds) if seconds else None
    kind = (payload.get("activityType") or {}).get("typeKey") or ""
    obs = []
    if seconds:
        add(obs, "kindly:training.duration", seconds / 60, local_day, start=start, end=end)
    distance = number(payload.get("distance"))
    if distance:
        add(obs, "kindly:training.distance", distance / 1000, local_day, start=start, end=end)
    add(obs, "kindly:training.avg_hr", payload.get("averageHR"), local_day, start=start, end=end)
    add(obs, "kindly:training.sets", payload.get("totalSets"), local_day, start=start, end=end)
    within = {"start": start, "end": end}
    add(obs, "kindly:training.max_hr", payload.get("maxHR"), local_day, **within)
    add(obs, "kindly:training.energy", payload.get("calories"), local_day, **within)
    add(obs, "kindly:training.load", payload.get("activityTrainingLoad"), local_day, **within)
    add(obs, "kindly:training.aerobic_te", payload.get("aerobicTrainingEffect"), local_day, **within)
    add(obs, "kindly:training.anaerobic_te", payload.get("anaerobicTrainingEffect"), local_day, **within)
    add(obs, "kindly:training.elevation_gain", payload.get("elevationGain"), local_day, **within)
    add(obs, "kindly:training.body_battery_change", payload.get("differenceBodyBattery"), local_day, **within)
    for zone in range(1, 6):
        add(
            obs,
            f"kindly:training.hr_zone{zone}",
            _scale(payload.get(f"hrTimeInZone_{zone}"), 1 / 60),
            local_day,
            **within,
        )
    detail = {"activity": kind}
    for field in ("calories", "maxHR", "totalReps"):
        if number(payload.get(field)) is not None:
            detail[field] = payload[field]
    return Result(
        Provenance.WEARABLE,
        episodes=[
            Ep("kindly:episode.training", local_day, start=start, end=end, detail=detail, observations=obs),
        ],
    )
