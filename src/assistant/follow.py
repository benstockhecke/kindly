"""
The assistant's entries follow the person's calendar (ADR-0191; request, 2026-12-16: "Wenn der Zeit-Assistent Termine
ändert, muss der kindly-Assistant natürlich seine Termine anpassen").

For each training the assistant put into kindly's calendar, from now on:

* made alongside an appointment (ADR-0189), e.g. the training planned in "Planung": it takes that appointment's
  day and time when the appointment is moved. If the appointment is gone, the person is told once; the training
  stays, the person decides.
* otherwise: when an appointment now lies on it, it moves to the free time of the same day nearest to where it was
  (a block set aside for sport first). Without room that day it stays, and the person is told.

Each change is told in the chat as a short note of kindly's own (no model, no cost); the mirror then writes the
calendar (planner/mirror.py, through the change signal). Runs in the assistant process every few minutes.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, time, timedelta

from django.conf import settings
from django.utils import timezone, translation
from django.utils.translation import gettext as _

from planner import entry as E
from planner import external, slots

logger = logging.getLogger("kindly.assistant")

AHEAD_DAYS = 31


def _minutes(start: time, end: time) -> int:
    return (datetime.combine(date.min, end) - datetime.combine(date.min, start)).seconds // 60


def _clashes(subject_id, day: date, start: time, end: time, skip: list[str], ways=(0, 0), training=False) -> bool:
    """Whether an appointment of the person's (not kindly's own entries) or a day away lies on this time or on the
    way there and back. For a training a block the person set aside for sport is no clash: it is where a training
    belongs (request, 2026-12-17: the same "moved" note came again and again)."""
    begin = slots._local(day, start) - timedelta(minutes=ways[0])
    finish = slots._local(day, end) + timedelta(minutes=ways[1])
    for a in external.appointments(subject_id, day, day):
        if a["ref"] in skip:
            continue
        if a["all_day"]:
            if a.get("away"):
                return True
            continue
        if training and slots.is_sport(a["title"]):
            continue
        if a["busy"] and a["start"] and a["end"] and a["start"] < finish and a["end"] > begin:
            return True
    return False


def _new_time(subject_id, entry, ways=(0, 0)) -> tuple[time, time] | None:
    """The free time of the entry's day nearest to where it was, a sport block first for a training; the way there
    and back must fit as well (request, 2026-12-16. None without room."""
    there, back = ways
    length = _minutes(entry.start, entry.end) + there + back  # the whole block: way, entry, way back
    training = entry.kind == "activity"
    found = slots.free(subject_id, entry.day, 1, max(10, length), training=training, without=entry.pk)[0]
    if found["away"]:
        return None
    wanted = datetime.combine(entry.day, entry.start) - timedelta(minutes=there)
    best = None
    for rank, windows in ((0, found["sport_blocks"]), (1, found["free"])):
        for a, b in windows:
            first = datetime.combine(entry.day, time.fromisoformat(a))
            last = datetime.combine(entry.day, time.fromisoformat(b)) - timedelta(minutes=length)
            if last < first:
                continue
            start = min(max(wanted, first), last)
            key = (rank, abs((start - wanted).total_seconds()))
            if best is None or key < best[0]:
                best = (key, start)
        if best is not None:
            break
    if best is None:
        return None
    start = best[1] + timedelta(minutes=there)
    return start.time(), (start + timedelta(minutes=_minutes(entry.start, entry.end))).time()


def _tell(subject_id, text: str) -> None:
    from .crypto import seal
    from .models import Message

    note = Message(subject_id=subject_id, role=Message.ASSISTANT, kind="calendar", status=Message.DONE, seen=False)
    note.box = seal(note, {"text": text})
    note.save()


def _when(day: date, start: time, end: time) -> str:
    return f"{day:%d.%m.} {start:%H:%M}–{end:%H:%M}"


def follow(subject_id, language: str = "de") -> int:
    """Bring the assistant's trainings of one person in line with their calendar; returns how many changed."""
    from planner.models import PLANNED, PlanEntry

    now = timezone.localtime(timezone.now())
    today = now.date()
    entries = PlanEntry.objects.filter(
        subject_id=subject_id,
        origin="assistant",
        status=PLANNED,
        weekly=False,
        day__gte=today,
        day__lte=today + timedelta(days=AHEAD_DAYS),
        start__isnull=False,
        end__isnull=False,
    ).order_by("day", "start")
    if not entries.exists():
        return 0
    near = {a["ref"]: a for a in external.appointments(subject_id, today, today + timedelta(days=AHEAD_DAYS + 7))}
    changed = 0
    with translation.override(language):
        for entry in entries:
            if slots._local(entry.day, entry.start) <= now:
                continue  # begun already: as it is
            box = E.text(entry)
            title = box.get("title") or "–"
            refs = [str(r) for r in box.get("alongside") or []]
            before = _when(entry.day, entry.start, entry.end)
            if refs:
                there = next((near[r] for r in refs if r in near), None)
                if there is None:
                    if not box.get("orphan"):
                        _tell(
                            subject_id,
                            _(
                                "The appointment “%(title)s” (%(when)s) goes with is no longer in your calendar. It "
                                "stays; tell me if it should go too."
                            )
                            % {"title": title, "when": before},
                        )
                        E.seal(entry, title, box.get("note", ""), {**_extra(box), "orphan": True})
                        entry.save(update_fields=["box"])
                    continue
                if there["all_day"] or not there["start"] or there["start"].date() != there["end"].date():
                    continue
                new = (there["start"].date(), there["start"].time(), there["end"].time())
                if new == (entry.day, entry.start, entry.end) and not box.get("orphan"):
                    continue
                if new != (entry.day, entry.start, entry.end):
                    entry.day, entry.start, entry.end = new
                    _tell(
                        subject_id,
                        _("I moved “%(title)s” from %(before)s to %(after)s, with its appointment.")
                        % {"title": title, "before": before, "after": _when(*new)},
                    )
                    changed += 1
                E.seal(entry, title, box.get("note", ""), _extra(box))  # found again: no longer orphaned
                entry.save(update_fields=["day", "start", "end", "box"])
                continue
            ways = slots.ways_of(box)
            if not _clashes(subject_id, entry.day, entry.start, entry.end, [], ways, entry.kind == "activity"):
                continue
            moved = _new_time(subject_id, entry, ways)
            if moved == (entry.start, entry.end):
                continue  # the nearest free time is where it is: nothing to move, nothing to tell
            if moved is None:
                if box.get("stuck") != before:
                    _tell(
                        subject_id,
                        _(
                            "An appointment now lies on “%(title)s” (%(when)s) or its way there or back, and that day "
                            "has no free time for it. It stays where it is; tell me what we do."
                        )
                        % {"title": title, "when": before},
                    )
                    E.seal(entry, title, box.get("note", ""), {**_extra(box), "stuck": before})
                    entry.save(update_fields=["box"])
                continue
            entry.start, entry.end = moved
            E.seal(entry, title, box.get("note", ""), _extra(box))
            entry.save(update_fields=["day", "start", "end", "box"])
            _tell(
                subject_id,
                _(
                    "An appointment now lies on “%(title)s” or its way there or back: I moved it from %(before)s "
                    "to %(after)s."
                )
                % {"title": title, "before": before, "after": _when(entry.day, *moved)},
            )
            changed += 1
    return changed


def _extra(box: dict) -> dict:
    return {
        "details": box.get("details", ""),
        "alongside": box.get("alongside") or [],
        "ways": box.get("ways") or [0, 0],
    }


def follow_all() -> int:
    """For everyone who uses the assistant (the assistant process, every few minutes)."""
    from core.rls import subject_context
    from planner.models import PLANNED, PlanEntry

    from .models import AssistantSettings

    changed = 0
    # across people: the database shows the assistant process only the assistant's planned entries (planner 0006)
    people = (
        PlanEntry.objects.filter(origin="assistant", status=PLANNED, day__gte=timezone.localdate())
        .values_list("subject_id", flat=True)
        .distinct()
    )
    for subject_id in list(people):
        try:
            with subject_context(subject_id):
                row = AssistantSettings.objects.filter(subject_id=subject_id).first()
                language = ((row.morning or {}).get("language") if row else None) or settings.LANGUAGE_CODE
                changed += follow(subject_id, language)
        except Exception as error:  # noqa: BLE001 - one person's trouble never stops the others
            logger.warning("trainings not followed: %s", type(error).__name__, exc_info=settings.DEBUG)
    return changed
