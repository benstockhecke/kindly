"""
Appointments from the person's calendars (ADR-0090), read from the raw
records of the calendar sources: shown in the week plan (read only) and,
summed up per day, for the assistant's hints on stress and time management.
"""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings

CALENDARS = ("gcal", "outlook", "outlook_write")  # outlook_write: read through Graph when switched on (ADR-0170)
DAY_FROM, DAY_TO = 8, 20  # the hours in which a free block is looked for
BACK_TO_BACK = timedelta(minutes=10)  # less than this between two appointments


def _labels() -> dict:
    from sources import registry

    found = {}
    for source in CALENDARS:
        try:
            found[source] = registry.get(source).label
        except registry.UnknownSource:
            continue
    return found


def _written(subject_id) -> tuple[set[str], tuple[str, ...]]:
    """How kindly knows the events it wrote itself (planner.mirror), so that read back from a calendar they are its
    own entries, not appointments (request, 2026-12-17: (their ids and iCal UIDs, the prefixes of their titles). The
    ids work without a prefix too; the iCal UID is how they show in a calendar read as a link."""
    from sources import registry, write_settings
    from sources.calendar_write import writers

    found, prefixes = set(), set()
    for conn in writers(subject_id):
        options = conn.options or {}
        for before in (options.get("events") or {}).values():
            if isinstance(before, dict):
                found |= {str(before[k]) for k in ("id", "ical") if before.get(k)}
        found |= {str(i) for i in options.get("former") or []}  # written before a change of calendar
        try:
            prefix = str(write_settings.values(conn, registry.get(conn.source)).get("prefix") or "").strip()
        except registry.UnknownSource:
            prefix = ""
        if prefix:
            prefixes.add(prefix)
    return found, tuple(prefixes)


def is_own(payload: dict, written: tuple[set[str], tuple[str, ...]]) -> bool:
    """An event read back that kindly wrote: by its id, its series, its iCal UID or the prefix of its title."""
    ids, prefixes = written
    if any(str(payload.get(k) or "") in ids for k in ("uid", "series", "ical_uid") if payload.get(k)):
        return True
    title = str(payload.get("title") or "")
    return any(title.startswith(p) for p in prefixes)


def calendar_key(source: str, name: str) -> str:
    """One calendar: a calendar read as a link is its source; through the Microsoft account each calendar by name."""
    return f"{source}:{name}" if source == "outlook_write" and name else source


def calendar_name(source: str, name: str, labels: dict | None = None) -> str:
    return name if source == "outlook_write" and name else str((labels or _labels()).get(source, source))


def ref_of(source: str, uid: str) -> str:
    """A short name for one appointment, to hand around instead of the source's own id (ADR-0182)."""
    import hashlib

    return hashlib.sha256(f"{source}|{uid}".encode()).hexdigest()[:12]


def _removal(subject_id) -> tuple[set[str], set[str]]:
    """(ids of appointments the person removed from here: waiting to be deleted there or deleted and not yet
    fetched as gone, names of the calendars kindly may delete from). Only Outlook through the Microsoft account has
    the right to write (ADR-0170); a calendar read as a link cannot be changed."""
    from sources.models import SourceConnection

    options = (
        SourceConnection.objects.filter(
            subject_id=subject_id, source="outlook_write", status=SourceConnection.Status.ACTIVE
        )
        .values_list("options", flat=True)
        .first()
    )
    if options is None:
        return set(), set()
    gone = {str(i) for key in ("remove", "removed") for i in options.get(key) or []}
    names = {str(c[1]) for c in options.get("calendars") or [] if isinstance(c, list) and len(c) >= 2}
    return gone, names


def remove(subject_id, refs) -> list[dict]:
    """Takes appointments of today or later out of the person's calendar, by their ``ref``: they are gone here at
    once, the worker deletes them there (planner.mirror). Only what ``appointments`` marks as removable. Returns
    what was removed."""
    from django.db import transaction
    from django.utils import timezone

    from core.routers import DATABASE
    from sources.models import SourceConnection

    today = timezone.localdate()
    wanted = set(refs)
    found = [a for a in appointments(subject_id, today, today + timedelta(days=31)) if a["removable"]]
    found = [a for a in found if a["ref"] in wanted and a["end_day"] >= today]
    if not found:
        return []
    with transaction.atomic(using=DATABASE):
        conn = (
            SourceConnection.objects.select_for_update()
            .filter(subject_id=subject_id, source="outlook_write", status=SourceConnection.Status.ACTIVE)
            .first()
        )
        if conn is None:
            return []
        options = dict(conn.options or {})
        waiting = list(options.get("remove") or [])
        options["remove"] = (waiting + [a["uid"] for a in found if a["uid"] not in waiting])[:200]
        options["due"] = True  # the writing job takes it (planner.mirror.push)
        conn.options = options
        conn.save(update_fields=["options", "updated_at"])
    return found


WAY_GAP = timedelta(minutes=90)  # a way to an appointment ends at most this long before it, a way back starts after
_ARROW = re.compile(r"\s*(?:->|→|=>|–>|—>)\s*")


def _way(title: str) -> tuple[str, str] | None:
    """ "Zuhause -> Studio": the places of a way, lower case; None when the title is no way."""
    parts = _ARROW.split(title.strip())
    if len(parts) != 2 or not all(p.strip() for p in parts):
        return None
    return parts[0].strip().casefold(), parts[1].strip().casefold()


def _same_place(place: str, appointment: dict) -> bool:
    words = f"{appointment['title']} {appointment['location']}".casefold()
    return bool(place) and (place in words or any(w and w in place for w in words.split() if len(w) > 3))


def ways(appointment: dict, around: list[dict]) -> list[dict]:
    """The ways to and from an appointment that go when it goes (request, 2026-12-15: "mehrere An- und Abfahrten nicht
    mitgelöscht"): an appointment with an arrow in its title ("Zuhause -> Studio") that ends at most WAY_GAP before
    it or starts at most WAY_GAP after it, and whose place is the appointment's (title or location), or whose way
    there and way back name the same place. Only removable ones; never the appointment itself."""
    start, end = appointment.get("start"), appointment.get("end")
    if start is None or end is None or _way(appointment["title"]):
        return []
    there = [
        (a, w)
        for a in around
        if a["removable"] and a["end"] is not None and (w := _way(a["title"]))
        if start - WAY_GAP <= a["end"] <= start + timedelta(minutes=5) and a["ref"] != appointment["ref"]
    ]
    back = [
        (a, w)
        for a in around
        if a["removable"] and a["start"] is not None and (w := _way(a["title"]))
        if end - timedelta(minutes=5) <= a["start"] <= end + WAY_GAP and a["ref"] != appointment["ref"]
    ]
    there_to = {w[1] for _a, w in there}
    back_from = {w[0] for _a, w in back}
    paired = there_to & back_from
    found = [a for a, w in there if _same_place(w[1], appointment) or w[1] in paired]
    found += [a for a, w in back if _same_place(w[0], appointment) or w[0] in paired]
    return found


def appointments(subject_id, first: date, last: date) -> list[dict]:
    """The occurrences touching the days ``first`` to ``last``, in kindly's time zone."""
    from sources.models import RawRecord

    local = ZoneInfo(settings.TIME_ZONE)
    labels = _labels()
    if not labels:
        return []
    begin = datetime.combine(first - timedelta(days=1), time(), local)
    finish = datetime.combine(last + timedelta(days=1), time(), local)
    rows = RawRecord.objects.filter(
        subject_id=subject_id,
        source__in=list(labels),
        data_type="events",
        deleted_at__isnull=True,
        occurred_at__gte=begin - timedelta(days=31),
        occurred_at__lt=finish,
    ).values_list("source", "payload")
    written = _written(subject_id)
    read_only = _read_calendars(subject_id)
    plan_only = _plan_calendars(subject_id)
    rule = shared(subject_id)
    known = _involvement(subject_id) if rule["calendars"] else {}
    gone, deletable = _removal(subject_id)
    from . import routines

    starts = routines.beginnings(subject_id)  # never load (request, 2026-12-20: daily routines
    found = []
    for source, p in rows:
        if not isinstance(p, dict) or is_own(p, written) or str(p.get("uid")) in gone:
            continue
        if source == "outlook_write" and read_only is not None and str(p.get("calendar") or "") not in read_only:
            continue  # a calendar no longer ticked: gone at once, not only after the next fetches
        try:
            if p.get("all_day"):
                start_day, end_day = date.fromisoformat(p["start"]), date.fromisoformat(p["end"]) - timedelta(days=1)
                start = end = None
            else:
                start = datetime.fromisoformat(p["start"]).astimezone(local)
                end = datetime.fromisoformat(p["end"]).astimezone(local)
                start_day, end_day = start.date(), max(start.date(), (end - timedelta(microseconds=1)).date())
        except (KeyError, TypeError, ValueError):
            continue
        if end_day < first or start_day > last:
            continue
        in_shared = source == "outlook_write" and str(p.get("calendar") or "") in rule["calendars"]
        other, why, waiting = _concerns(p, rule, known) if in_shared else (False, "", False)
        found.append(
            {
                "source": source,
                "uid": str(p.get("uid") or ""),
                "ref": ref_of(source, str(p.get("uid") or "")),
                "removable": source == "outlook_write" and str(p.get("calendar") or "") in deletable,
                "source_label": labels[source],
                "title": str(p.get("title") or ""),
                "location": str(p.get("location") or ""),
                "calendar": str(p.get("calendar") or ""),  # through Graph: the calendar's name there (ADR-0170)
                # which calendar it belongs to, by name, and a key for the assistant's rights (assistant/calendars.py)
                "calendar_name": calendar_name(source, str(p.get("calendar") or ""), labels),
                "calendar_key": calendar_key(source, str(p.get("calendar") or "")),
                "all_day": bool(p.get("all_day")),
                # a calendar only for orientation: never busy time, never a day away (request, 2026-12-17
                "plan": (plan := source == "outlook_write" and str(p.get("calendar") or "") in plan_only),
                # someone else's appointment in a shared calendar: shown, never the person's time (ADR-0191)
                "others": other,
                "others_why": why,
                "shared": in_shared,
                "to_assess": waiting,
                "busy": bool(p.get("busy")) and not plan and not other,
                # holds its time, but is no load: a daily routine by the person's list (planner.routines)
                "routine": routines.matches(str(p.get("title") or ""), starts),
                "tentative": bool(p.get("tentative")),
                "away": bool(p.get("away")) and not plan and not other,
                "start": start,
                "end": end,
                "start_day": start_day,
                "end_day": end_day,
            }
        )
    found.sort(key=lambda a: (a["start_day"], a["start"] or datetime.min.replace(tzinfo=local)))
    return found


def own(subject_id, first: date, last: date, calendar: str, key: str) -> list[dict]:
    """kindly's own entries on these days (planned, done, did not happen; weekly ones on their weekday), in the form
    of ``appointments``, for the assistant (request, 2026-12-17: it sees what it put in the calendar and can offer to
    take it out). Read from kindly's plan, not from the calendar there: they are there because kindly wrote them.
    ``ref``: the entry's own (planner.entry.ref); a weekly one is one entry for all its weeks."""
    from .entry import ref, text
    from .mirror import SHOWN
    from .models import PLANNED, PlanEntry
    from .slots import ways_of

    local = ZoneInfo(settings.TIME_ZONE)
    entries = PlanEntry.objects.filter(subject_id=subject_id, status__in=SHOWN)
    found = [(e, e.day) for e in entries.filter(weekly=False, day__gte=first, day__lte=last)]
    for e in entries.filter(weekly=True, status=PLANNED, day__lte=last):
        day = first + timedelta(days=(e.day.weekday() - first.weekday()) % 7)
        while day <= last:
            if day >= e.day:
                found.append((e, day))
            day += timedelta(days=7)
    shown = []
    for e, day in sorted(found, key=lambda x: (x[1], x[0].start or time())):
        box = text(e)
        start = datetime.combine(day, e.start, local) if e.start else None
        end = datetime.combine(day, e.end, local) if start and e.end and e.end > e.start else start
        there, back = ways_of(box)
        shown.append(
            {
                "source": "kindly",
                "uid": str(e.uid),
                "ref": ref(e),
                "removable": e.status == PLANNED,
                "by_kindly": True,
                "status": e.status,
                "weekly": e.weekly,
                "ways": (there, back),
                "source_label": calendar,
                "title": str(box.get("title") or ""),
                "location": "",
                "calendar": calendar,
                "calendar_name": calendar,
                "calendar_key": key,
                "all_day": start is None,
                # shown as free there (request, 2026-12-18: held, but no load
                "busy": start is not None and not box.get("free"),
                "free": bool(box.get("free")),
                "tentative": False,
                "away": False,
                "start": start,
                "end": end,
                "start_day": day,
                "end_day": day,
            }
        )
    return shown


def remove_own(subject_id, refs) -> list[str]:
    """Takes kindly's own planned entries out, by their ``ref``: deleted here, the worker deletes them in the calendar
    there (planner.mirror), their ways there and back with them. Returns the titles removed."""
    from django.utils import timezone

    from .entry import ref, text
    from .models import PLANNED, PlanEntry

    wanted = set(refs)
    today = timezone.localdate()
    removed = []
    for e in PlanEntry.objects.filter(subject_id=subject_id, status=PLANNED):
        if ref(e) in wanted and (e.weekly or e.day >= today):
            removed.append(str(text(e).get("title") or ""))
            e.delete()
    return removed


def _plan_calendars(subject_id) -> set[str]:
    """The names of the Outlook calendars only for orientation (request, 2026-12-17: "Ich möchte, dass Termine im
    Kalender Planung nicht als belegte Zeit zählt"): a plan or template, shown but never busy time."""
    from sources.models import SourceConnection

    options = (
        SourceConnection.objects.filter(subject_id=subject_id, source="outlook_write")
        .values_list("options", flat=True)
        .first()
    ) or {}
    chosen = set((options.get("write") or {}).get("plan_calendars") or [])
    return {str(c[1]) for c in options.get("readable") or [] if isinstance(c, list) and len(c) >= 2 and c[0] in chosen}


def shared(subject_id) -> dict:
    """The calendars the person shares with others, and how to tell their appointments (request, 2026-12-18,
    ADR-0191): ``calendars`` (as in the events), ``titles`` (beginnings of titles, lower case, that are never the
    person's time there), ``note`` (the person's description, for the assistant's assessment)."""
    from sources.models import SourceConnection

    options = (
        SourceConnection.objects.filter(subject_id=subject_id, source="outlook_write")
        .values_list("options", flat=True)
        .first()
    ) or {}
    chosen = options.get("write") or {}
    given = str(chosen.get("not_busy_titles") or "")
    return {
        # chosen by id, the events name their calendar (as _plan_calendars)
        "calendars": {
            str(c[1])
            for c in options.get("readable") or []
            if isinstance(c, list) and len(c) >= 2 and c[0] in set(chosen.get("shared_calendars") or [])
        },
        "titles": tuple(w.strip().lower() for w in given.replace(";", ",").split(",") if w.strip()),
        "note": str(chosen.get("shared_note") or "").strip(),
        # how the assistant's last assessment went (assistant/involve.py), for the reasons of a check
        "state": options.get("assessing") if isinstance(options.get("assessing"), dict) else {},
    }


def fingerprint(title: str, calendar: str, note: str) -> str:
    """What an assessment was made of: it is made again when the title or the description changes."""
    import hashlib

    return hashlib.sha256(f"{title.strip().lower()}|{calendar}|{note}".encode()).hexdigest()


def _involvement(subject_id) -> dict[str, tuple[bool, str, str]]:
    from .models import Involvement

    return {
        uid: (involves, by, fp)
        for uid, involves, by, fp in Involvement.objects.filter(subject_id=subject_id).values_list(
            "uid", "involves", "by", "fingerprint"
        )
    }


def _concerns(p: dict, rule: dict, known: dict) -> tuple[bool, str, bool]:
    """(someone else's, why: "person", "rule" or "assessed", waiting for an assessment) for an appointment of a
    shared calendar. The person's word comes first, then the beginning of the title, then the assistant's
    assessment of the title as it is now; one not yet assessed counts as the person's."""
    uid, title = str(p.get("uid") or ""), str(p.get("title") or "")
    found = known.get(uid)
    if found is not None and found[1] == "person":
        return (not found[0], "person", False)
    if rule["titles"] and title.strip().lower().startswith(rule["titles"]):
        return (True, "rule", False)
    if not rule["note"]:
        return (False, "", False)
    if found is not None and found[2] == fingerprint(title, str(p.get("calendar") or ""), rule["note"]):
        return (not found[0], "assessed" if not found[0] else "", False)
    return (False, "", True)


def _read_calendars(subject_id) -> set[str] | None:
    """The names of the Outlook calendars the person ticked for reading (request, 2026-12-13; None: none ticked, the
    main calendar and kindly's are read as before."""
    from sources.models import SourceConnection

    options = (
        SourceConnection.objects.filter(subject_id=subject_id, source="outlook_write")
        .values_list("options", flat=True)
        .first()
    ) or {}
    chosen = set((options.get("write") or {}).get("read_calendars") or [])
    if not chosen:
        return None
    return {str(c[1]) for c in options.get("readable") or [] if isinstance(c, list) and len(c) >= 2 and c[0] in chosen}


def per_day(found: list[dict], first: date, last: date) -> dict[date, list[dict]]:
    """Each appointment on every day it touches (all-day entries over several days too)."""
    days: dict[date, list[dict]] = defaultdict(list)
    for a in found:
        day = max(a["start_day"], first)
        while day <= min(a["end_day"], last):
            days[day].append(a)
            day += timedelta(days=1)
    return days


def load(found: list[dict], day: date) -> dict:
    """How full one day is: busy minutes (overlaps merged), appointments,
    appointments right after one another, the longest free block between
    8 am and 8 pm, busy minutes from 7 pm, first start and last end."""
    local = ZoneInfo(settings.TIME_ZONE)
    midnight = datetime.combine(day, time(), local)
    spans = sorted(
        (max(a["start"], midnight), min(a["end"], midnight + timedelta(days=1)))
        for a in found
        if not a["all_day"]
        and a["busy"]
        and not a.get("routine")  # a daily routine: no load (request, 2026-12-20
        and a["start"]
        and a["end"]
        and a["start"] < midnight + timedelta(days=1)
        and a["end"] > midnight
    )
    merged: list[list[datetime]] = []
    back_to_back = 0
    for start, end in spans:
        if merged and start - merged[-1][1] < BACK_TO_BACK:
            back_to_back += 1  # no time to breathe in between
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)  # overlapping time counts once
        else:
            merged.append([start, end])
    busy = sum((e - s).total_seconds() for s, e in merged) / 60
    evening_from = midnight + timedelta(hours=19)
    evening = sum(max(0.0, (e - max(s, evening_from)).total_seconds()) for s, e in merged) / 60
    window_from, window_to = midnight + timedelta(hours=DAY_FROM), midnight + timedelta(hours=DAY_TO)
    free, cursor = 0.0, window_from
    for s, e in merged:
        if e <= window_from or s >= window_to:
            continue
        free = max(free, (max(s, window_from) - cursor).total_seconds() / 60)
        cursor = max(cursor, min(e, window_to))
    free = max(free, (window_to - cursor).total_seconds() / 60)
    all_day = [a for a in found if a["all_day"]]
    return {
        "date": day.isoformat(),
        "appointments": len(spans),
        "busy_minutes": round(busy),
        "back_to_back": back_to_back,
        "longest_free_minutes_8_to_20": round(free),
        "evening_busy_minutes": round(evening),
        "first_start": merged[0][0].strftime("%H:%M") if merged else None,
        "last_end": merged[-1][1].strftime("%H:%M") if merged else None,
        "all_day_entries": len(all_day),
        "routines_not_counted": sum(1 for a in found if a.get("routine") and not a["all_day"]),
        "away": any(a.get("away") for a in found),
    }


def connected_sources(subject_id) -> dict:
    """{source: label} of the calendars the person connected and kindly reads (the calendar widget's choice)."""
    from sources.models import SourceConnection

    labels = _labels()
    found = (
        SourceConnection.objects.filter(subject_id=subject_id, source__in=CALENDARS)
        .exclude(source="outlook_write", options__opted_in=[])
        .exclude(source="outlook_write", options__opted_in__isnull=True)
        .values_list("source", flat=True)
    )
    return {source: labels[source] for source in sorted(set(found)) if source in labels}


def calendar_choices(subject_id) -> dict:
    """{calendar_key: name} of each calendar the person reads, one by one (request, 2026-12-18: the calendar widget
    shows the calendars the person chooses, each in its colour): every Outlook calendar kindly can read, a calendar
    read as a link as itself, and whatever else appears in the next days."""
    from django.utils import timezone

    from sources.models import SourceConnection

    labels = _labels()
    sources = connected_sources(subject_id)
    found: dict[str, str] = {}
    for source in sources:
        if source != "outlook_write":
            found[calendar_key(source, "")] = str(labels.get(source, source))
            continue
        options = (
            SourceConnection.objects.filter(subject_id=subject_id, source=source)
            .values_list("options", flat=True)
            .first()
        ) or {}
        names = _read_calendars(subject_id)
        if names is None:
            names = {str(c[1]) for c in options.get("readable") or [] if isinstance(c, list) and len(c) >= 2}
        for name in sorted(n for n in names if n):
            found[calendar_key(source, name)] = name
    if sources:
        today = timezone.localdate()
        for a in appointments(subject_id, today, today + timedelta(days=7)):
            found.setdefault(a["calendar_key"], a["calendar_name"])
    return found


def connected(subject_id) -> bool:
    return bool(connected_sources(subject_id))
