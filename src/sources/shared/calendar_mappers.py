"""
Calendar appointments in the common model (ADR-0090): per day the busy
time, the number of appointments and the busy time in the evening. Only
appointments marked busy count; all-day entries (holidays, birthdays) and
blocks longer than a day do not. Titles and locations stay in the raw
record (health.mapping: free text is never copied into the model).

Each day is the appointment's own local day (the offset in the calendar).
Overlapping appointments add up: double-booked time counts twice.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from health.mapping import Result, add, aware_time, mapper
from health.models import Provenance

EVENING = 19  # from 7 pm
MAX_LENGTH = timedelta(hours=24)


def segments(start: datetime, end: datetime):
    """(day, minutes, minutes from 7 pm) per local day the appointment touches."""
    moment = start
    while moment < end:
        midnight = datetime.combine(moment.date() + timedelta(days=1), datetime.min.time(), moment.tzinfo)
        stop = min(end, midnight)
        evening_start = max(
            moment, datetime.combine(moment.date(), datetime.min.time(), moment.tzinfo) + timedelta(hours=EVENING)
        )
        evening = max(0.0, (stop - evening_start).total_seconds() / 60)
        yield moment.date(), (stop - moment).total_seconds() / 60, evening
        moment = stop


def appointment(payload, record):
    observations: list = []
    if not isinstance(payload, dict) or payload.get("all_day") or not payload.get("busy"):
        return Result(Provenance.APP)
    start, end = aware_time(payload.get("start")), aware_time(payload.get("end"))
    if start is None or end is None or end - start > MAX_LENGTH:
        return Result(Provenance.APP)
    add(observations, "kindly:calendar.count", 1, start.date(), start=start, end=end)
    for day, minutes, evening in segments(start, end):
        if minutes > 0:
            add(observations, "kindly:calendar.busy", round(minutes), day, start=start, end=end)
        if evening > 0:
            add(observations, "kindly:calendar.evening", round(evening), day, start=start, end=end)
    return Result(Provenance.APP, observations=observations)


def register(source: str) -> None:
    mapper(source, "events", 1)(appointment)
