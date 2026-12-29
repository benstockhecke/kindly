"""
ResMed in the common model (ADR-0015): the daily summary of the therapy
night and the mask-on intervals. Part of the ResMed source module (ADR-0030).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from health.mapping import Ep, Result, add, day_of, mapper, number
from health.models import Provenance


def _mask_intervals(values, payload, record):
    """The mask-on intervals of a therapy day: MaskOn/MaskOff are minutes from
    the start of the therapy day (12:00 local), unused slots are -1.
    On every used day the
    intervals add up to Duration. Minutes are counted as elapsed time, so a
    night across a clock change still has its real length."""
    try:
        noon = datetime.fromisoformat(payload.get("day_starts") or "")
        zone = ZoneInfo(record.occurred_tz or "Europe/Berlin")
    except (ValueError, KeyError):
        return []
    noon = (noon if noon.tzinfo else noon.replace(tzinfo=zone)).astimezone(UTC)
    on, off = values.get("MaskOn"), values.get("MaskOff")
    on = on if isinstance(on, list) else [on]
    off = off if isinstance(off, list) else [off]
    intervals = []
    for a, b in zip(on, off):
        if number(a) is not None and number(b) is not None and 0 <= a < b <= 1440:
            intervals.append((noon + timedelta(minutes=a), noon + timedelta(minutes=b)))
    return intervals


@mapper("resmed", "daily", 2)
def resmed_daily(payload, record):
    """Version 2 (ADR-0016): also one episode per mask-on interval, for
    linking the night with the watch. Its day is the day of waking up
    (therapy day + 1), like Garmin's nights; the day's values (AHI, leak,
    pressure) stay values of the therapy day."""
    day = day_of(payload.get("therapy_day"))
    values = payload.get("values") or {}
    obs = []
    if day is None:
        return Result(Provenance.MEDICAL_DEVICE)
    common = {"start": record.occurred_at, "tz": record.occurred_tz}
    for field, concept in (
        ("Duration", "kindly:cpap.usage"),
        ("AHI", "kindly:cpap.ahi"),
        ("OAI", "kindly:cpap.oai"),
        ("CAI", "kindly:cpap.cai"),
        ("Leak.95", "kindly:cpap.leak95"),
        ("MaskPress.95", "kindly:cpap.pressure95"),
    ):
        add(obs, concept, values.get(field), day, **common)
    if not values.get("Duration"):
        obs = [o for o in obs if o.concept == "kindly:cpap.usage"]  # unused day: only "0 minutes"
    episodes = [
        Ep(
            "kindly:episode.cpap",
            day + timedelta(days=1),
            start=start,
            end=end,
            tz=record.occurred_tz or "",
            detail={"therapy_day": day.isoformat()},
        )
        for start, end in _mask_intervals(values, payload, record)
    ]
    return Result(Provenance.MEDICAL_DEVICE, observations=obs, episodes=episodes)


LARGE_LEAK = 0.4  # L/s = 24 L/min, the limit ResMed itself names "large leak" (myAir, AirView)
EVENT_CONCEPTS = (
    ("Obstructive", "kindly:cpap.events_obstructive"),
    ("Central", "kindly:cpap.events_central"),
    ("Hypopnea", "kindly:cpap.events_hypopnea"),
)


def _flat(periods, name) -> list[float]:
    return [v for p in periods if isinstance(p, dict) for v in (p.get(name) or []) if number(v) is not None]


@mapper("resmed", "night", 1)
def resmed_night(payload, record):
    """The course of the night (ADR-0161) as values of the therapy day, like AHI: the events counted by kind, the
    minutes summed up. Only counting and summing up what the device recorded."""
    from statistics import mean, median

    day = day_of(payload.get("therapy_day"))
    if day is None:
        return Result(Provenance.MEDICAL_DEVICE)
    obs = []
    if payload.get("events_recorded"):
        kinds = [e.get("type", "") for e in payload.get("events") or [] if isinstance(e, dict)]
        for word, concept in EVENT_CONCEPTS:
            add(obs, concept, sum(1 for k in kinds if word in k), day)
        add(obs, "kindly:cpap.events_unclassified", sum(1 for k in kinds if k == "Apnea"), day)
        add(obs, "kindly:cpap.csr_minutes", number(payload.get("csr_minutes")) or 0, day)
    periods = payload.get("periods") or []
    leak = _flat(periods, "leak")
    if leak:
        add(obs, "kindly:cpap.leak_median", round(median(leak), 3), day)
        add(obs, "kindly:cpap.leak_large", sum(1 for v in leak if v > LARGE_LEAK), day)
    for name, concept in (("pressure", "kindly:cpap.pressure_median"), ("resp_rate", "kindly:cpap.resp_rate")):
        found = _flat(periods, name)
        if found:
            add(obs, concept, round(median(found), 2), day)
    spo2, pulse = _flat(periods, "spo2"), _flat(periods, "pulse")
    if spo2:
        add(obs, "kindly:cpap.spo2_avg", round(mean(spo2), 1), day)
        add(obs, "kindly:cpap.spo2_min", min(spo2), day)
    if pulse:
        add(obs, "kindly:cpap.pulse_avg", round(mean(pulse), 1), day)
    return Result(Provenance.MEDICAL_DEVICE, observations=obs)


# --- Own entries ----------------------------------------------------------------------------------
