"""
Habitify in the common model (ADR-0092): per day how many habits were due
and how many of them were kept. Skipped habits are not due that day. For a
bad habit (one to break), "completed" means it was avoided.
"""

from __future__ import annotations

from health.mapping import Result, add, day_of, mapper
from health.models import Provenance


@mapper("habitify", "journal", 1)
def habitify_journal(payload, record):
    observations: list = []
    day = day_of(payload.get("date")) if isinstance(payload, dict) else None
    status = payload.get("status") if isinstance(payload, dict) else None
    if day is None or status not in ("completed", "failed", "inprogress"):
        return Result(Provenance.SELF)
    add(observations, "kindly:habits.due", 1, day)
    if status == "completed":
        add(observations, "kindly:habits.kept", 1, day)
    return Result(Provenance.SELF, observations=observations)


@mapper("habitify", "habits", 1)
def habitify_habits(payload, record):
    """The list of habits is read by the habits page; no values come from it."""
    return Result(Provenance.SELF)
