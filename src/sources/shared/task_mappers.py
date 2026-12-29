"""
Tasks in the common model (ADR-0091): tasks done per day (from the completed
tasks), tasks open and overdue per day (from the daily count). No text.
"""

from __future__ import annotations

from zoneinfo import ZoneInfo

from django.conf import settings

from health.mapping import Result, add, aware_time, day_of, mapper, number
from health.models import Provenance


def completed(payload, record):
    observations: list = []
    done = aware_time(payload.get("completed_at")) if isinstance(payload, dict) else None
    if done is not None:
        add(observations, "kindly:tasks.done", 1, done.astimezone(ZoneInfo(settings.TIME_ZONE)).date(), start=done)
    return Result(Provenance.APP, observations=observations)


def daily(payload, record):
    observations: list = []
    day = day_of(payload.get("date")) if isinstance(payload, dict) else None
    if day is not None:
        if number(payload.get("open")) is not None:
            add(observations, "kindly:tasks.open", payload["open"], day)
        if number(payload.get("overdue")) is not None:
            add(observations, "kindly:tasks.overdue", payload["overdue"], day)
    return Result(Provenance.APP, observations=observations)


def used_as_is(payload, record):
    """Open tasks and the names of projects or lists are read by the pages
    (state of kindly's tasks, choosing where they go); no values come from them."""
    return Result(Provenance.APP)


def register(source: str, target_type: str) -> None:
    mapper(source, "completed", 1)(completed)
    mapper(source, "daily", 1)(daily)
    mapper(source, "tasks", 1)(used_as_is)
    mapper(source, target_type, 1)(used_as_is)
