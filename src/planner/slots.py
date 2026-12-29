"""
Free times and sport blocks for proposals (request, 2026-12-09, ADR-0138): when the assistant proposes a time for a
training or another entry, it looks at what is already planned. Busy are the connected calendars' appointments
(Google, Outlook; "free" ones and those without a time do not block, a day marked "away" blocks the whole day)
and kindly's own entries with a time. A block in the calendar that says it is for sport (Training, Laufen,
Gym ...) is the person's own time for sport: a training may go there, nothing else.

Only times come out of here, never titles: what the assistant needs is when, not what.
"""

from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import timezone

from . import external

EARLIEST, LATEST = time(7), time(21)  # the hours proposals stay within
DEFAULT_MINUTES = 30  # an own entry with a start and no end
# German writes compounds (Lauftraining, Wassersport, Yogakurs): the longer stems count inside words, the short
# ones only as words of their own; "Transport" is no sport.
SPORT = re.compile(
    r"(?<!tran)sport|training|trainier|gym|fitness|workout|work-out|jogg|yoga|pilates|schwimm|swim|spinning|"
    r"crossfit|boulder|kletter|tennis|padel|fu(ss|ß)ball|rudern|wander|physio|reha\b|"
    r"\b(lauf|laufen|run|running|rad|radfahren|bike|cycling|kraft|studio|walk|walking|hike|hiking)\b",
    re.I,
)


def is_sport(title: str) -> bool:
    return bool(SPORT.search(title or ""))


# a break is held time, but no load (request, 2026-12-18: "Die Mittagspause zählt als Belastung")
REST = re.compile(r"pause|\b(mittag|lunch|break|siesta|nap|nickerchen|power ?nap)\b", re.I)


def is_rest(title: str) -> bool:
    return bool(REST.search(title or ""))


def _local(day: date, t: time) -> datetime:
    return datetime.combine(day, t, ZoneInfo(settings.TIME_ZONE))


def _own(subject_id, first: date, last: date, without=None) -> list[dict]:
    """kindly's own entries with a time on these days (weekly ones on their weekday); ``without``: the pk of an
    entry left out (the one that is being moved, planner/follow.py)."""
    from .entry import text
    from .models import PLANNED, PlanEntry

    found = []
    entries = PlanEntry.objects.filter(subject_id=subject_id, status=PLANNED, start__isnull=False).exclude(pk=without)
    for e in entries.filter(weekly=False, day__gte=first, day__lte=last):
        found.append((e, e.day))
    for e in entries.filter(weekly=True, day__lte=last):
        day = first + timedelta(days=(e.day.weekday() - first.weekday()) % 7)
        while day <= last:
            if day >= e.day:
                found.append((e, day))
            day += timedelta(days=7)
    spans = []
    for e, day in found:
        box = text(e)
        there, back = ways_of(box)  # the way there and back of an assistant's entry block the calendar too
        start = _local(day, e.start)
        end = _local(day, e.end) if e.end and e.end > e.start else start + timedelta(minutes=DEFAULT_MINUTES)
        spans.append(
            {
                "start": start - timedelta(minutes=there),
                "end": end + timedelta(minutes=back),
                "sport": e.kind == "activity" and is_sport(box.get("title", "")),
                # shown as free in the calendar: it still holds its time here, but is no load (request, 2026-12-18
                "free": bool(box.get("free")),
            }
        )
    return spans


MOST_WAY = 120  # minutes of a way there or back


def ways_of(box: dict) -> tuple[int, int]:
    """(minutes of the way there, minutes of the way back) of an entry, from its box (request, 2026-12-16."""
    found = box.get("ways") if isinstance(box, dict) else None
    try:
        there, back = (int(found[0]), int(found[1])) if isinstance(found, list) and len(found) == 2 else (0, 0)
    except (TypeError, ValueError):
        return 0, 0
    return max(0, min(there, MOST_WAY)), max(0, min(back, MOST_WAY))


def blocks(subject_id, first: date, last: date, only: set[str] | None = None, skip=(), without=None) -> dict:
    """Per day: busy spans, sport spans and whether the person is away. Spans as (start, end) datetimes.
    ``only``: the calendar keys to look at (the assistant's rights to read, assistant/calendars.py), None: all;
    ``skip``: refs of appointments that do not count (an entry made alongside one, request, 2026-12-16."""
    days = {first + timedelta(days=i): {"busy": [], "sport": [], "away": False} for i in range((last - first).days + 1)}
    for a in external.appointments(subject_id, first, last):
        if (only is not None and a["calendar_key"] not in only) or a["ref"] in skip:
            continue
        if a["all_day"]:
            if a.get("away"):
                day = max(a["start_day"], first)
                while day <= min(a["end_day"], last):
                    days[day]["away"] = True
                    day += timedelta(days=1)
            continue
        if not a["start"] or not a["end"] or a.get("others"):  # someone else's: never the person's time
            continue
        if a.get("plan"):  # a plan only for orientation: its sport times still say where a training fits
            if not is_sport(a["title"]):
                continue
        elif not a["busy"]:
            continue
        kind = "sport" if is_sport(a["title"]) else "busy"
        day = max(a["start"].date(), first)
        while day <= min(a["end"].date(), last):
            days[day][kind].append((a["start"], a["end"]))
            day += timedelta(days=1)
    for s in _own(subject_id, first, last, without):
        days[s["start"].date()]["sport" if s["sport"] else "busy"].append((s["start"], s["end"]))
    return days


def _merge(spans):
    merged: list[list[datetime]] = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return merged


def free(
    subject_id,
    first: date,
    days: int,
    minutes: int,
    training: bool = False,
    only: set[str] | None = None,
    without=None,
) -> list[dict]:
    """Free windows of at least ``minutes`` between 7 and 21 h, per day. For a training the sport blocks are
    named first: the person set that time aside for it."""
    last = first + timedelta(days=days - 1)
    now = timezone.localtime(timezone.now())
    found = []
    for day, b in blocks(subject_id, first, last, only, without=without).items():
        window_from, window_to = max(_local(day, EARLIEST), now), _local(day, LATEST)
        busy = b["busy"] if training else b["busy"] + b["sport"]
        windows, cursor = [], window_from
        if not b["away"]:
            for s, e in _merge(busy) + [[window_to, window_to]]:
                if s > cursor and (min(s, window_to) - cursor) >= timedelta(minutes=minutes):
                    windows.append([cursor.strftime("%H:%M"), min(s, window_to).strftime("%H:%M")])
                cursor = max(cursor, e)
                if cursor >= window_to:
                    break
        sport = (
            [
                [s.strftime("%H:%M"), e.strftime("%H:%M")]
                for s, e in _merge(b["sport"])
                if (e - s) >= timedelta(minutes=minutes) and e > now
            ]
            if training and not b["away"]
            else []
        )
        found.append({"date": day.isoformat(), "away": b["away"], "sport_blocks": sport, "free": windows})
    return found


def clash(
    subject_id,
    day: date,
    start: time,
    end: time,
    training: bool = False,
    skip=(),
    ways: tuple[int, int] = (0, 0),
    without=None,
) -> str:
    """Why this time does not fit ("" when it does): an appointment in any calendar, the person away, the end not
    after the start. Free times are looked for between 7 and 21 h; a time the person names may be any
    (ADR-0189: before 07:00 was refused). ``skip``: refs of appointments the entry goes alongside."""
    if end <= start:
        return "the end after the start, on the same day"
    b = blocks(subject_id, day, day, skip=skip, without=without)[day]  # without: the entry that is being changed
    if b["away"]:
        return "the person is away that day"
    # the way there and back must be free as well (request, 2026-12-16
    begin, finish = _local(day, start) - timedelta(minutes=ways[0]), _local(day, end) + timedelta(minutes=ways[1])
    if any(s < finish and e > begin for s, e in b["busy"]):
        return "it overlaps an appointment; call find_free_times"
    if not training and any(s < finish and e > begin for s, e in b["sport"]):
        return "it overlaps time the person set aside for sport"
    return ""
