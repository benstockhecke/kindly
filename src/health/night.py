"""
The course of one night (ADR-0161): the CPAP device and the watch on one time axis. From the CPAP card the mask-on
periods, the breathing events, leak, pressure, breathing rate and, with a finger sensor, blood oxygen and pulse,
minute by minute (``resmed/night``); from Garmin the night's sleep, the pulse every two minutes and the blood oxygen
by the hour. Only a display of the person's own values, side by side: no line of a limit, nothing computed from one
source about the other (docs/zweckbestimmung.md).

This module collects the night's data; ``payload`` shapes it for the API (health/api.py, ADR-0162). How it is
shown (rows on one time axis, figures, table) is the app's business: frontend/src/features/night.

Read from the raw records in the person's own context (Row-Level Security), like the energy page reads the pulse.
The CPAP card has local times of the device; the person named its time zone on upload. Garmin gives GMT.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

EVENT_KINDS = (("Obstructive", "obstructive"), ("Central", "central"), ("Hypopnea", "hypopnea"))
DEVICE, WATCH = "device", "watch"


def _payload(subject_id, source, data_type, key):
    from sources.models import RawRecord

    found = (
        RawRecord.objects.filter(
            subject_id=subject_id, source=source, data_type=data_type, source_key=key, deleted_at__isnull=True
        )
        .values_list("payload", flat=True)
        .first()
    )
    return found if isinstance(found, dict) else None


def _ms(value) -> datetime | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return datetime.fromtimestamp(value / 1000, tz=UTC)
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace(" ", "T")).replace(tzinfo=UTC)
        except ValueError:
            return None
    return None


def _local(text, zone) -> datetime | None:
    try:
        moment = datetime.fromisoformat(text)
    except (TypeError, ValueError):
        return None
    return (moment if moment.tzinfo else moment.replace(tzinfo=zone)).astimezone(UTC)


def _kind(text: str) -> str:
    return next((key for word, key in EVENT_KINDS if word in text), "other")


def _number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def collect(subject_id, day: date) -> dict:
    """What there is for the night before ``day`` (the day of waking up)."""
    found = {"day": day, "cpap": None, "garmin": None}
    night = _payload(subject_id, "resmed", "night", (day - timedelta(days=1)).isoformat())
    if night:
        try:
            zone = ZoneInfo(night.get("tz") or "Europe/Berlin")
        except (KeyError, ValueError):
            zone = ZoneInfo("Europe/Berlin")
        periods, series = [], {k: [] for k in ("leak", "pressure", "resp_rate", "spo2", "pulse")}
        for period in night.get("periods") or []:
            start = _local(period.get("start"), zone)
            if start is None:
                continue
            periods.append((start, start + timedelta(minutes=period.get("minutes") or 0)))
            for name in series:
                for minute, value in enumerate(period.get(name) or []):
                    if _number(value):
                        series[name].append((start + timedelta(minutes=minute, seconds=30), value))
        events = []
        for event in night.get("events") or []:
            at = _local(event.get("at"), zone)
            if at is not None:
                events.append((at, _kind(event.get("type", "")), event.get("type", ""), event.get("duration_s")))
        series["leak"] = [(t, v * 60) for t, v in series["leak"]]  # L/s -> L/min, as ResMed shows it
        found["cpap"] = {
            "periods": periods,
            "events": sorted(events, key=lambda e: e[0]),
            "series": series,
            "events_recorded": bool(night.get("events_recorded")),
        }
    sleep = _payload(subject_id, "garmin", "sleep", day.isoformat())
    if sleep:
        start, end = _ms(sleep.get("sleepStartTimestampGMT")), _ms(sleep.get("sleepEndTimestampGMT"))
        pulse = []
        for key in ((day - timedelta(days=1)).isoformat(), day.isoformat()):
            for item in (_payload(subject_id, "garmin", "heart_rate", key) or {}).get("heartRateValues") or []:
                if isinstance(item, list) and len(item) == 2 and _number(item[1]):
                    moment = _ms(item[0])
                    if moment is not None:
                        pulse.append((moment, item[1]))
        oxygen = []
        for item in (_payload(subject_id, "garmin", "spo2", day.isoformat()) or {}).get("spO2HourlyAverages") or []:
            if isinstance(item, list) and len(item) == 2 and _number(item[1]):
                moment = _ms(item[0])
                if moment is not None:
                    oxygen.append((moment + timedelta(minutes=30), item[1]))  # the middle of its hour
        phases = {k: sleep.get(f"{k}SleepSeconds") for k in ("deep", "light", "rem", "awake")}
        found["garmin"] = {
            "sleep": (start, end) if start and end else None,
            "pulse": sorted(pulse),
            "spo2": sorted(oxygen),
            "phases": phases,
        }
    return found


def window(found) -> tuple[datetime, datetime] | None:
    """From the full hour before the first to the full hour after the last bar: a clean axis."""
    moments = []
    if found["cpap"]:
        moments += [t for p in found["cpap"]["periods"] for t in p]
    if found["garmin"] and found["garmin"]["sleep"]:
        moments += list(found["garmin"]["sleep"])
    if not moments:
        return None
    start = min(moments).replace(minute=0, second=0, microsecond=0)
    end = max(moments).replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    return start, end


# what a series is and where it comes from: (key, unit, source, where in ``collect``'s result)
SERIES = (
    ("leak", "L/min", DEVICE, ("cpap", "series", "leak")),
    ("pressure", "cmH2O", DEVICE, ("cpap", "series", "pressure")),
    ("resp_rate", "/min", DEVICE, ("cpap", "series", "resp_rate")),
    ("pulse", "/min", DEVICE, ("cpap", "series", "pulse")),
    ("pulse", "/min", WATCH, ("garmin", "pulse")),
    ("spo2", "%", DEVICE, ("cpap", "series", "spo2")),
    ("spo2", "%", WATCH, ("garmin", "spo2")),
)
LARGE_LEAK = 24  # L/min, the limit ResMed itself names "large leak"


def _dig(found, path):
    for key in path:
        found = found.get(key) if isinstance(found, dict) else None
        if found is None:
            return []
    return found


def payload(subject_id, day: date, zone) -> dict:
    """The night for the API: times as ISO text with the person's zone, values as numbers; nothing formatted and
    nothing laid out (that is the app's part). ``reach``: how many seconds around a point a series still counts as
    having a value (the watch's blood oxygen is hourly)."""
    found = collect(subject_id, day)
    span = window(found)
    result = {
        "day": day,
        "time_zone": str(zone),
        "empty": span is None,
        "start": None,
        "end": None,
        "spans": [],
        "events": [],
        "events_recorded": False,
        "series": [],
        "phases": None,
        "figures": None,
    }
    if span is None:
        return result
    start, end = span
    cpap, garmin = found["cpap"], found["garmin"]

    def local(moment):
        return moment.astimezone(zone)

    result["start"], result["end"] = local(start), local(end)
    if garmin and garmin["sleep"]:
        a, b = garmin["sleep"]
        result["spans"].append({"key": "sleep", "source": WATCH, "intervals": [{"start": local(a), "end": local(b)}]})
    if cpap and cpap["periods"]:
        result["spans"].append(
            {
                "key": "mask",
                "source": DEVICE,
                "intervals": [{"start": local(a), "end": local(b)} for a, b in cpap["periods"]],
            }
        )
    if cpap:
        result["events_recorded"] = cpap["events_recorded"] or bool(cpap["events"])
        result["events"] = [
            {"at": local(t), "kind": kind, "type": text, "seconds": seconds if _number(seconds) else None}
            for t, kind, text, seconds in cpap["events"]
        ]
    for key, unit, source, path in SERIES:
        points = [(t, v) for t, v in _dig(found, path) if start <= t <= end]
        if points:
            hourly = (key, source) == ("spo2", WATCH)
            result["series"].append(
                {
                    "key": key,
                    "unit": unit,
                    "source": source,
                    "reach": 2100 if hourly else 150,
                    "gap": 4200 if hourly else 300,
                    "points": [[round(t.timestamp()), round(v, 2)] for t, v in points],
                }
            )
    figures = {
        "mask_minutes": None,
        "sleep_minutes": None,
        "events": None,
        "large_leak_minutes": None,
        "lowest_spo2": None,
    }
    if cpap and cpap["periods"]:
        figures["mask_minutes"] = round(sum((b - a).total_seconds() for a, b in cpap["periods"]) / 60)
    if garmin and garmin["sleep"]:
        a, b = garmin["sleep"]
        figures["sleep_minutes"] = round((b - a).total_seconds() / 60)
    if result["events_recorded"]:
        figures["events"] = len(result["events"])
    if cpap and cpap["series"]["leak"]:
        figures["large_leak_minutes"] = sum(1 for _t, v in cpap["series"]["leak"] if v > LARGE_LEAK)
    if cpap and cpap["series"]["spo2"]:
        figures["lowest_spo2"] = min(v for _t, v in cpap["series"]["spo2"])
    result["figures"] = figures
    phases = garmin["phases"] if garmin else {}
    if any(_number(v) for v in phases.values()):
        result["phases"] = {k: round(v / 60) if _number(v) else 0 for k, v in phases.items()}
    return result
