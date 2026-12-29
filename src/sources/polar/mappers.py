"""
Polar in the common model (ADR-0015, ADR-0097). Field names from the
AccessLink v3 reference; not checked against real data yet. Polar's own
scores (sleep score, Nightly Recharge, ANS charge, cardio load) get concepts
of their own: they are Polar's algorithms and not comparable with Garmin's.
Raise a version whenever what a mapper produces changes.
"""

from __future__ import annotations

from django.utils.dateparse import parse_duration

from health.mapping import Ep, Obs, Result, add, aware_time, day_of, mapper, number
from health.models import Provenance

from .adapter import _local_time


def _minutes(value):
    """Seconds as minutes."""
    value = number(value)
    return None if value is None else value / 60


def _duration_minutes(value):
    """ISO 8601 duration ("PT2H44M") as minutes."""
    found = parse_duration(value) if isinstance(value, str) else None
    return None if found is None else found.total_seconds() / 60


@mapper("polar", "sleep", 1)
def polar_sleep(payload, record):
    day = day_of(payload.get("date"))
    start, end = aware_time(payload.get("sleep_start_time")), aware_time(payload.get("sleep_end_time"))
    if day is None:
        return Result(Provenance.WEARABLE)
    stages = [number(payload.get(k)) for k in ("light_sleep", "deep_sleep", "rem_sleep")]
    asleep = sum(s for s in stages if s is not None)
    within = {"start": start, "end": end}
    night = []
    if asleep:
        night.append(Obs("loinc:93832-4", asleep / 3600, day, **within))
    add(night, "kindly:sleep.deep", _minutes(payload.get("deep_sleep")), day, **within)
    add(night, "kindly:sleep.light", _minutes(payload.get("light_sleep")), day, **within)
    add(night, "kindly:sleep.rem", _minutes(payload.get("rem_sleep")), day, **within)
    add(night, "kindly:sleep.awake", _minutes(payload.get("total_interruption_duration")), day, **within)
    add(night, "kindly:polar.sleep_score", payload.get("sleep_score"), day, **within)
    add(night, "kindly:polar.sleep_charge", payload.get("sleep_charge"), day, **within)
    add(night, "kindly:polar.continuity", payload.get("continuity"), day, **within)
    add(night, "kindly:sleep.cycles", payload.get("sleep_cycles"), day, **within)
    if not night:
        return Result(Provenance.WEARABLE)
    return Result(
        Provenance.WEARABLE, episodes=[Ep("kindly:episode.sleep", day, start=start, end=end, observations=night)]
    )


@mapper("polar", "nightly_recharge", 1)
def polar_recharge(payload, record):
    day = day_of(payload.get("date"))
    obs = []
    if day:
        add(obs, "kindly:hrv.night_rmssd", payload.get("heart_rate_variability_avg"), day)
        add(obs, "kindly:sleep.hr_avg", payload.get("heart_rate_avg"), day)
        add(obs, "kindly:sleep.respiration_avg", payload.get("breathing_rate_avg"), day)
        add(obs, "kindly:polar.recharge_status", payload.get("nightly_recharge_status"), day)
        add(obs, "kindly:polar.ans_charge", payload.get("ans_charge"), day)
    return Result(Provenance.WEARABLE, observations=obs)


@mapper("polar", "activities", 1)
def polar_activity(payload, record):
    day = day_of(payload.get("start_time"))
    obs = []
    if day:
        add(obs, "loinc:41950-7", payload.get("steps"), day)
        distance = number(payload.get("distance_from_steps"))
        if distance is not None:
            add(obs, "kindly:activity.distance", distance / 1000, day)
        add(obs, "kindly:energy.total", payload.get("calories"), day)
        add(obs, "kindly:energy.active", payload.get("active_calories"), day)
        add(obs, "kindly:activity.active_minutes", _duration_minutes(payload.get("active_duration")), day)
    return Result(Provenance.WEARABLE, observations=obs)


@mapper("polar", "cardio_load", 1)
def polar_cardio_load(payload, record):
    day = day_of(payload.get("date"))
    obs = []
    if day:
        add(obs, "kindly:polar.cardio_load", payload.get("cardio_load"), day)
        add(obs, "kindly:polar.strain", payload.get("strain"), day)
        add(obs, "kindly:polar.tolerance", payload.get("tolerance"), day)
        add(obs, "kindly:polar.load_ratio", payload.get("cardio_load_ratio"), day)
    return Result(Provenance.ESTIMATE, observations=obs)


@mapper("polar", "exercises", 1)
def polar_exercise(payload, record):
    start = _local_time(payload.get("start_time"), payload.get("start_time_utc_offset"))
    if start is None:
        return Result(Provenance.WEARABLE)
    day = start.date()  # the local day of the training
    minutes = _duration_minutes(payload.get("duration"))
    end = start + parse_duration(payload["duration"]) if minutes else None
    within = {"start": start, "end": end}
    obs = []
    add(obs, "kindly:training.duration", minutes, day, **within)
    distance = number(payload.get("distance"))
    if distance:
        add(obs, "kindly:training.distance", distance / 1000, day, **within)
    heart = payload.get("heart_rate") if isinstance(payload.get("heart_rate"), dict) else {}
    add(obs, "kindly:training.avg_hr", heart.get("average"), day, **within)
    add(obs, "kindly:training.max_hr", heart.get("maximum"), day, **within)
    add(obs, "kindly:training.energy", payload.get("calories"), day, **within)
    pro = payload.get("training_load_pro") if isinstance(payload.get("training_load_pro"), dict) else {}
    add(obs, "kindly:polar.training_load", pro.get("cardio-load", payload.get("training_load")), day, **within)
    for zone in payload.get("heart_rate_zones") or []:
        index = zone.get("index") if isinstance(zone, dict) else None
        if isinstance(index, int) and 0 <= index <= 4:
            add(obs, f"kindly:training.hr_zone{index + 1}", _duration_minutes(zone.get("in-zone")), day, **within)
    detail = {"activity": str(payload.get("detailed_sport_info") or payload.get("sport") or "").lower()}
    return Result(
        Provenance.WEARABLE,
        episodes=[Ep("kindly:episode.training", day, start=start, end=end, detail=detail, observations=obs)],
    )


@mapper("polar", "physical_info", 1)
def polar_physical(payload, record):
    """As set in Polar Flow (weight typed in or from a scale, VO2max from the fitness test)."""
    day = day_of(payload.get("modified") or payload.get("created"))
    obs = []
    if day:
        add(obs, "loinc:29463-7", payload.get("weight"), day)
        add(obs, "kindly:vo2max", payload.get("vo2_max"), day)
    return Result(Provenance.SELF, observations=obs)
