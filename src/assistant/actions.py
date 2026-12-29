"""
What the assistant does in the person's calendar (request, 2026-12-17: "dem Assistenten das Recht geben, Termine
selbständig zu ändern, erstellen oder zu löschen"). The same steps for an entry the person confirms with a button
(views.confirm) and for one the assistant makes itself, when the person gave it full rights (``auto`` in
``AssistantSettings.calendars``): enter an entry in kindly's calendar, change one of kindly's own entries, take
entries out. Each step checks again what the person allows (assistant/calendars.py) and that the time is free.

What it can never do: change an appointment of the person's own calendars (only take it out, where kindly may
write there, ADR-0182), or act on a day in the past.
"""

from __future__ import annotations

from datetime import date, time

from django.utils import timezone

AUTO = "auto"
MOST = 15  # changes of one answer (the morning analysis plans a week)


def auto(subject_id) -> bool:
    """Whether the person lets the assistant change the calendar without asking."""
    from .models import AssistantSettings

    row = AssistantSettings.objects.filter(subject_id=subject_id).values_list("calendars", flat=True).first()
    return isinstance(row, dict) and row.get(AUTO) is True


def when(day: date, start: time | None, end: time | None) -> str:
    if start is None:
        return f"{day:%d.%m.}"
    return f"{day:%d.%m.}, {start:%H:%M}–{end:%H:%M}" if end else f"{day:%d.%m.}, {start:%H:%M}"


def make_entry(subject_id, proposal: dict):
    """An entry in kindly's calendar, at a time checked again now (ADR-0138). Returns (entry, "") or (None, why)."""
    from datetime import date as day_of

    from planner import entry as E
    from planner import slots
    from planner.models import PLANNED, PlanEntry

    from .calendars import OWN, of_person

    day, start, end = (
        day_of.fromisoformat(proposal["date"]),
        time.fromisoformat(proposal["start"]),
        time.fromisoformat(proposal["end"]),
    )
    if day < timezone.localdate():
        return None, "the day is past"
    if not of_person(subject_id).may_write(OWN):
        return None, "the person does not let you add entries; they can allow it in your settings"
    why = slots.clash(
        subject_id,
        day,
        start,
        end,
        proposal.get("training", False),
        skip=proposal.get("alongside") or [],
        ways=tuple(proposal.get("ways") or (0, 0)),
    )
    if why:
        return None, why
    entry = PlanEntry(
        subject_id=subject_id,
        kind="activity" if proposal.get("training") else "other",
        day=day,
        start=start,
        end=end,
        origin="assistant",
        status=PLANNED,
    )
    # the details go into the calendar, the appointments it goes alongside let it follow them (ADR-0191)
    E.seal(
        entry,
        proposal["title"],
        "",
        {
            "details": "\n".join(proposal.get("details") or []),
            "alongside": proposal.get("alongside") or [],
            "ways": list(proposal.get("ways") or [0, 0]),
            **({"free": True} if proposal.get("free") else {}),
        },
    )
    entry.save()
    return entry, ""


def own_entry(subject_id, ref: str):
    """kindly's own planned entry by its ref (planner.entry.ref), today or later, or a weekly one; None otherwise."""
    from planner.entry import ref as ref_of
    from planner.models import PLANNED, PlanEntry

    today = timezone.localdate()
    for e in PlanEntry.objects.filter(subject_id=subject_id, status=PLANNED):
        if ref_of(e) == ref and (e.weekly or e.day >= today):
            return e
    return None


def change_entry(subject_id, change: dict):
    """One of kindly's own entries at another day or time, with another title or details. ``change``: "ref" and any of
    "date", "start", "end", "title", "details", "ways", "free". Returns (label of what it is now, "") or ("", why)."""
    from planner import entry as E
    from planner import slots

    from .calendars import OWN, of_person

    if not of_person(subject_id).may_write(OWN):
        return "", "the person does not let you change entries; they can allow it in your settings"
    entry = own_entry(subject_id, str(change.get("ref") or ""))
    if entry is None:
        return "", "ref: one of kindly's own planned entries from get_calendar (by_kindly, removable)"
    box = E.text(entry)
    day = date.fromisoformat(change["date"]) if change.get("date") else entry.day
    start = time.fromisoformat(change["start"]) if change.get("start") else entry.start
    end = time.fromisoformat(change["end"]) if change.get("end") else entry.end
    if day < timezone.localdate():
        return "", "the day is past"
    if entry.weekly and day != entry.day:
        return "", "a weekly entry keeps its day; change its time, or remove it and enter a new one"
    ways = tuple(change["ways"]) if isinstance(change.get("ways"), list | tuple) else slots.ways_of(box)
    if (
        start is not None
        and end is not None
        and (day, start, end, ways) != (entry.day, entry.start, entry.end, slots.ways_of(box))
    ):
        why = slots.clash(
            subject_id,
            day,
            start,
            end,
            entry.kind == "activity",
            skip=box.get("alongside") or [],
            ways=ways,
            without=entry.pk,
        )
        if why:
            return "", why
    title = str(change.get("title") or box.get("title") or "–").strip()
    extra = {k: v for k, v in box.items() if k not in ("title", "note")}
    if isinstance(change.get("details"), list):
        extra["details"] = "\n".join(str(x).strip()[:120] for x in change["details"][:15] if str(x).strip())
    extra["ways"] = list(ways)
    if isinstance(change.get("free"), bool):  # shown as free in the calendar, or busy again
        extra.pop("free", None)
        if change["free"]:
            extra["free"] = True
    entry.day, entry.start, entry.end = day, start, end
    E.seal(entry, title, str(box.get("note") or ""), extra)
    entry.save(update_fields=["day", "start", "end", "box"])
    return f"{title} ({when(day, start, end)})", ""


def remove(subject_id, refs: list[str]) -> list[str]:
    """Takes entries out: kindly's own from its plan, appointments of the person's calendars where kindly may delete
    (ADR-0182). Each checked again against what the person allows. Returns the titles taken out."""
    from datetime import timedelta

    from planner import external

    from .calendars import OWN, of_person

    rights = of_person(subject_id)
    today = timezone.localdate()
    writable = {
        a["ref"]: a
        for a in external.appointments(subject_id, today, today + timedelta(days=31))
        if rights.may_write(a["calendar_key"]) and a["removable"]
    }
    theirs = [r for r in refs if r in writable]
    own = [r for r in refs if r.startswith("plan-")] if rights.may_write(OWN) else []
    removed = external.remove_own(subject_id, own) if own else []
    if theirs:
        removed += [a["title"] for a in external.remove(subject_id, theirs)]
    return removed
