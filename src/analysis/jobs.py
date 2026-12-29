"""This app's kinds of work for the worker (ADR-0099)."""

from __future__ import annotations

from core.jobs import DAILY, SOON, Kind, register


def register_kinds() -> None:
    from . import engine, schedule

    register(
        Kind(
            "analysis.run",
            SOON,
            lambda: engine.pending_runs(limit=20),
            lambda ref, subject_id: engine.process_run(int(ref), subject_id),
        )
    )
    register(
        Kind("analysis.daily", DAILY, schedule.due, lambda ref, subject_id: schedule.refresh(int(ref), subject_id))
    )
