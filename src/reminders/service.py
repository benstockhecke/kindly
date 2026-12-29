"""
When reminders are due (ADR-0048): occurrences of a day from the reminders'
times and weekdays, with their state. "Due" means: the time has come today
and nothing marked it done (the thing itself or the person).
"""

from __future__ import annotations

import uuid
from datetime import date, datetime

from django.utils import timezone

from .kinds import KINDS
from .models import DISMISSED, DONE, MAILED, Reminder, ReminderMark


def _applies(reminder, day: date) -> bool:
    return (
        reminder.active
        and (not reminder.weekdays or day.weekday() in reminder.weekdays)
        and (reminder.start is None or reminder.start <= day)
        and (reminder.end is None or day <= reminder.end)
    )


def occurrences(subject_id, day: date, now: datetime | None = None) -> list[dict]:
    now = timezone.localtime(now) if now else timezone.localtime()
    from types import SimpleNamespace

    from core.modules import catalogue_off

    from .kinds import REMINDER_MODULE

    # a building block the administration switched off (ADR-0143) or gave to groups without this person (ADR-0146):
    # its reminders rest
    off = catalogue_off("module", SimpleNamespace(subject_id=subject_id))
    reminders = [
        r
        for r in Reminder.objects.filter(subject_id=subject_id, active=True, module_paused=False)
        if _applies(r, day) and r.kind in KINDS and REMINDER_MODULE.get(r.kind) not in off
    ]
    marks = {
        (m.reminder_id, m.time, m.state)
        for m in ReminderMark.objects.filter(subject_id=subject_id, day=day, reminder__in=reminders)
    }
    found = []
    for r in reminders:
        kind = KINDS[r.kind]
        for time in sorted(r.times):
            state = "open"
            if (r.id, time, DONE) in marks or (kind.done and kind.done(r, day, time)):
                state = DONE
            elif (r.id, time, DISMISSED) in marks:
                state = DISMISSED
            due = day < now.date() or (day == now.date() and time <= now.strftime("%H:%M"))
            found.append(
                {
                    "reminder": r,
                    "uid": r.uid,
                    "time": time,
                    "day": day,
                    "title": kind.title(r),
                    "url": kind.url(r),
                    "state": state,
                    "due": due,
                    "mailed": (r.id, time, MAILED) in marks,
                }
            )
    return sorted(found, key=lambda o: o["time"])


def due(subject_id, now: datetime | None = None) -> list[dict]:
    now = timezone.localtime(now) if now else timezone.localtime()
    return [o for o in occurrences(subject_id, now.date(), now) if o["due"] and o["state"] == "open"]


def today_lines(subject_id, day: date) -> list[dict]:
    """For the widget "Today": the open reminders of the day (due ones first)."""
    lines = [o for o in occurrences(subject_id, day) if o["state"] == "open"]
    return [
        {
            "title": o["title"],
            "time": o["time"],
            "url": o["url"],
            "due": o["due"],
            "reminder": str(o["uid"]),
            "day": day.isoformat(),
        }
        for o in sorted(lines, key=lambda o: (not o["due"], o["time"]))
    ]


def mark(subject_id, uid, day: date, time: str, state: str) -> bool:
    try:
        uid = uuid.UUID(str(uid))
    except ValueError:
        return False
    reminder = Reminder.objects.filter(subject_id=subject_id, uid=uid).first()
    if reminder is None or time not in reminder.times or state not in (DONE, DISMISSED, MAILED):
        return False
    ReminderMark.objects.get_or_create(subject_id=subject_id, reminder=reminder, day=day, time=time, state=state)
    return True


def for_thing(subject_id, kind: str, ref: str):
    return Reminder.objects.filter(subject_id=subject_id, kind=kind, ref=ref).first()


def set_for_thing(
    subject_id, kind: str, ref: str, times: list[str], *, weekdays=None, by_email=False, start=None, end=None
) -> Reminder | None:
    """Create, change or (without times) remove the reminder of a thing,
    e.g. a medication's intake times."""
    found = for_thing(subject_id, kind, ref)
    if not times:
        if found:
            found.delete()
        return None
    found = found or Reminder(subject_id=subject_id, kind=kind, ref=ref)
    found.times, found.weekdays, found.by_email, found.start, found.end = (
        sorted(set(times)),
        weekdays or [],
        by_email,
        start,
        end,
    )
    found.save()
    return found
