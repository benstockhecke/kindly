"""This app's section of the personal data export (ADR-0098, accounts.data)."""

from __future__ import annotations

from core.contributions import export


def plan(user) -> list:
    """The week plan (ADR-0045) with titles and notes decrypted."""
    from .entry import text
    from .models import PlanEntry

    return [
        {
            "day": e.day,
            "start": e.start,
            "end": e.end,
            "weekly": e.weekly,
            "kind": e.kind,
            "status": e.status,
            "origin": e.origin,
            **text(e),
        }
        for e in PlanEntry.objects.filter(subject_id=user.subject_id)
    ]


def load_rules(user) -> list:
    """Beginnings of titles that never count as load (planner.routines), decrypted."""
    from . import routines

    return routines.rules(user.subject_id)


def register() -> None:
    export.add("calendar", plan, order=110)
    export.add("calendar_load_rules", load_rules, order=111)
