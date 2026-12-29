"""This app's section of the personal data export (ADR-0098, accounts.data): reminders and what was
ticked off (test of 2026-12-07, DB-01)."""

from __future__ import annotations

from core.contributions import export


def reminders(user) -> list:
    from core import notes

    from .models import Reminder, ReminderMark

    marks: dict = {}
    for m in ReminderMark.objects.filter(subject_id=user.subject_id).order_by("day", "time"):
        marks.setdefault(m.reminder_id, []).append({"day": m.day, "time": m.time, "state": m.state, "at": m.at})
    return [
        {
            "kind": r.kind,
            **(notes.for_export(r.box, subject_id=r.subject_id, ref=f"rem-{r.uid}") if r.box else {}),
            "times": r.times,
            "weekdays": r.weekdays,
            "start": r.start,
            "end": r.end,
            "by_email": r.by_email,
            "active": r.active,
            "created_at": r.created_at,
            "marks": marks.get(r.pk, []),
        }
        for r in Reminder.objects.filter(subject_id=user.subject_id).order_by("created_at")
    ]


def register() -> None:
    export.add("reminders", reminders, order=350)
