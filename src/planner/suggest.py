"""
Suggestions for a person's calendar from someone they share with (ADR-0046).

The person allows it per share ("may suggest entries for my calendar", an
account share only). Then the other side can enter suggestions; each starts
as "suggested" and becomes part of the week only when the person accepts it.

What the other side sees of the calendar: only their own suggestions and
what became of them (waiting, accepted, declined, done). Never the person's
own entries. The database enforces this (planner migration 0002): inside
``sharing.context.viewing`` a row is visible, insertable and removable for
the suggesting account only if it is their own suggestion and the share
allows suggestions. Everything here runs inside that context.
"""

from __future__ import annotations

import uuid

from django.utils.translation import gettext as _

from . import entry as E
from .models import DECLINED, PROFESSIONAL, SUGGESTED, PlanEntry

PERMISSION = "suggest_plan"
MAX_OPEN = 20  # waiting suggestions per share at a time


def allowed(share) -> bool:
    return share.with_account and PERMISSION in (share.items or [])


def _own(share, viewer_subject_id):
    return PlanEntry.objects.filter(subject_id=share.subject_id, suggested_by=viewer_subject_id, origin=PROFESSIONAL)


def listed(share, viewer_subject_id) -> list[dict]:
    found = []
    for e in _own(share, viewer_subject_id).order_by("-day", "start")[:60]:
        t = E.text(e)
        found.append(
            {
                "uid": e.uid,
                "title": t.get("title", "–"),
                "note": t.get("note", ""),
                "day": e.day,
                "start": e.start,
                "end": e.end,
                "weekly": e.weekly,
                "kind_label": e.get_kind_display(),
                "status": e.status,
                "status_label": e.get_status_display(),
                "waiting": e.status == SUGGESTED,
                "declined": e.status == DECLINED,
            }
        )
    return found


def add(share, viewer_subject_id, post) -> str:
    """Enter a suggestion; "" when done, else what is wrong."""
    if not allowed(share):
        return _("This person has not allowed suggestions for their calendar.")
    fields, error = E.read(post)
    if fields is None:
        return error
    if _own(share, viewer_subject_id).filter(status=SUGGESTED).count() >= MAX_OPEN:
        return _("There are already %(n)s suggestions waiting for the person's decision.") % {"n": MAX_OPEN}
    title, note = fields.pop("title"), fields.pop("note")
    entry = PlanEntry(
        subject_id=share.subject_id, origin=PROFESSIONAL, suggested_by=viewer_subject_id, status=SUGGESTED, **fields
    )
    E.seal(entry, title, note)
    entry.save()
    return ""


def withdraw(share, viewer_subject_id, uid) -> bool:
    try:
        uid = uuid.UUID(str(uid))
    except ValueError:
        return False
    found = _own(share, viewer_subject_id).filter(uid=uid, status=SUGGESTED)
    return bool(found.delete()[0])


def waiting(subject_id) -> int:
    """How many suggestions wait for the person's decision (start page)."""
    return PlanEntry.objects.filter(subject_id=subject_id, status=SUGGESTED).count()


def topic_routine(
    subject_id, key: str, title: str, note: str, weekdays: tuple, start, end, kind: str = "activity"
) -> int:
    """A topic's own suggestion for the week (Zielgruppen Z1): weekly entries that wait as suggestions until the
    person takes them or declines them, never a duty. ``key`` (kept in the sealed box) marks them, so a topic
    suggests the same once. Returns how many entries were added (0: already suggested before)."""
    from datetime import timedelta

    from django.utils import timezone

    from core import notes

    from .models import TOPIC

    if topic_suggested(subject_id, key):
        return 0
    today = timezone.localdate()
    added = 0
    for weekday in weekdays:
        day = today + timedelta(days=(weekday - today.weekday()) % 7 or 7)
        entry = PlanEntry(
            subject_id=subject_id, origin=TOPIC, status=SUGGESTED, kind=kind, day=day, start=start, end=end, weekly=True
        )
        entry.box = notes.encrypt(
            {"title": title[: E.MAX_TITLE], "note": note[: E.MAX_NOTE], "topic": key},
            subject_id=subject_id,
            ref=E.ref(entry),
        )
        entry.save()
        added += 1
    return added


def topic_suggested(subject_id, key: str) -> bool:
    """Whether a topic suggested this before (taken, declined or still waiting)."""
    from .models import TOPIC

    return any(E.text(e).get("topic") == key for e in PlanEntry.objects.filter(subject_id=subject_id, origin=TOPIC))
