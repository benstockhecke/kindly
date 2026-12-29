"""This app's section of the personal data export (ADR-0098, accounts.data): the plan, with where each
task came from (test of 2026-12-07, DB-01)."""

from __future__ import annotations

from core.contributions import export


def plan(user) -> list:
    from core import notes

    from .models import Task
    from .service import ref

    return [
        {
            **notes.for_export(t.box, subject_id=t.subject_id, ref=ref(t)),
            "kind": t.kind,
            "spec": t.spec,
            "times": t.times,
            "weekdays": t.weekdays,
            "start": t.start,
            "end": t.end,
            "status": t.status,
            "origin": t.origin,
            "done_days": t.done_days,
            "created_at": t.created_at,
        }
        for t in Task.objects.filter(subject_id=user.subject_id).order_by("created_at")
    ]


def register() -> None:
    export.add("care_plan", plan, order=360)
