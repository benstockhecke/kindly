"""What is planned for one day (ADR-0047): the person's calendar entries of
that day, weekly ones included, without declined suggestions."""

from __future__ import annotations

from datetime import date, datetime

from .entry import text
from .models import DECLINED, PlanEntry


def entries_on(subject_id, day: date) -> list[dict]:
    found = []
    for e in PlanEntry.objects.filter(subject_id=subject_id).exclude(status=DECLINED):
        if (e.weekly and e.day <= day and e.day.weekday() == day.weekday()) or (not e.weekly and e.day == day):
            found.append(
                {"title": text(e).get("title", "–"), "start": e.start, "end": e.end, "kind": e.kind, "status": e.status}
            )
    return sorted(found, key=lambda i: (i["start"] is None, i["start"] or datetime.min.time(), i["title"].lower()))
