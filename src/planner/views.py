"""
The calendar (ADR-0045): the structure of a week, not daily values.
Appointments, activities, routines (every week on the same day) and rests;
the activities of the topic "drive and mood" appear in it too. Entries that
a therapist or an assistant suggest later wait for the person's yes.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, time, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from core import spa
from core.rls import ensure_subject

from . import entry as E
from .models import DECLINED, DONE, KINDS, PLANNED, SKIPPED, SUGGESTED, PlanEntry


def _monday(day: date) -> date:
    return day - timedelta(days=day.weekday())


def act(request, post) -> bool:
    """What the calendar can do, from ``post``: "add" an entry, or with the "uid" of one of the person's entries
    "edit", "delete", "accept"/"decline" a suggestion, "done"/"skipped", "move" (dragged in the grid: "from_day",
    "day", "start"). False when the entry is not theirs or a move makes no sense. What there is to say goes to
    the messages. For the page's forms and the API."""
    subject_id = request.user.subject_id
    action = post.get("action")
    if action == "add":
        fields, error = E.read(post)
        if fields is None:
            messages.error(request, error)
            return True
        title, note = fields.pop("title"), fields.pop("note")
        entry = PlanEntry(subject_id=subject_id, **fields)
        E.seal(entry, title, note)
        entry.save()
        messages.success(request, _("Entered."))
        return True
    uid = _uuid(str(post.get("uid") or ""))
    entry = PlanEntry.objects.filter(uid=uid, subject_id=subject_id).first() if uid else None
    if entry is None:
        return False
    if action == "delete":
        entry.delete()
    elif action in ("accept", "decline") and entry.status == SUGGESTED:
        entry.status = PLANNED if action == "accept" else DECLINED
        entry.save(update_fields=["status"])
    elif action in ("done", "skipped") and not entry.weekly and entry.status != SUGGESTED:
        entry.status = DONE if action == "done" else SKIPPED
        entry.save(update_fields=["status"])
    elif action == "edit" and entry.status != SUGGESTED:
        fields, error = E.read(post)
        if fields is None:
            messages.error(request, error)
            return True
        title, note = fields.pop("title"), fields.pop("note")
        for name, value in fields.items():
            setattr(entry, name, value)
        E.seal(entry, title, note)
        entry.save()
        messages.success(request, _("Saved."))
    elif action == "move" and entry.status != SUGGESTED:
        # dragged in the grid: the same length at the new place; a routine
        # keeps its first week and moves by the days it was dragged
        try:
            shown, to = date.fromisoformat(post.get("from_day", "")), date.fromisoformat(post.get("day", ""))
        except ValueError:
            return False
        start = E.clock(post.get("start"))
        if start is None or entry.start is None:
            return False
        if entry.end is not None:
            length = _minutes(entry.end) - _minutes(entry.start)
            finish = _minutes(start) + length
            if finish >= 24 * 60:
                messages.error(request, _("The entry would end after midnight."))
                return True
            entry.end = time(finish // 60, finish % 60)
        entry.day = entry.day + (to - shown) if entry.weekly else to
        entry.start = start
        entry.save(update_fields=["day", "start", "end"])
    return True


def _clock(value) -> str:
    return value.strftime("%H:%M") if value else ""


def _shown(item: dict) -> dict:
    """One entry of a day as the page shows it; what it is, in the product's words, in ``meta``."""
    from django.urls import reverse

    meta = [str(item["kind_label"])]
    status = item.get("status")
    if status == "tentative":
        meta.append(_("tentative"))
    if item.get("free"):
        meta.append(_("shown as free"))
    if item.get("place"):
        meta.append(item["place"])
    if item.get("weekly"):
        meta.append(_("weekly"))
    if status == SUGGESTED:
        meta.append(_("suggested by %(who)s") % {"who": item.get("origin_label", "")})
    elif status == DONE:
        meta.append("✓")
    own = bool(item.get("own"))
    start, end = item.get("start"), item.get("end")
    return {
        "uid": str(item["uid"]) if own else None,
        "title": item["title"],
        "note": item.get("note", ""),
        "kind": item["kind"],
        "meta": " · ".join(meta),
        "time": _clock(start) + (f"–{_clock(end)}" if start and end else ""),
        "start": _clock(start),
        "end": _clock(end),
        "weekly": bool(item.get("weekly")),
        "status": status or "",
        "own": own,
        "editable": own and bool(item.get("editable")),
        "entry_day": item.get("entry_day"),
        "ics": reverse("planner:ics", args=[item["uid"]]) if own and status != SUGGESTED else "",
        "rate": reverse("mind:activities") if not own and item["kind"] == "activity" else "",
        "begin": item.get("from"),
        "finish": item.get("to"),
        "lane": item.get("lane", 0),
        "lanes": item.get("lanes", 1),
    }


def week_data(user, offset: int = 0, chosen: date | None = None) -> dict:
    """One week of the calendar for the API: its seven days with the entries (the person's own, the planned
    activities of "drive and mood", appointments of connected calendars), each timed entry with its minutes and
    its lane beside overlapping ones. ``chosen`` (a day) names its week."""
    from django.utils import formats

    subject_id = user.subject_id
    today = timezone.localdate()
    offset = max(-52, min(52, offset))
    if chosen is not None:  # a day was chosen: its week
        offset = (_monday(chosen) - _monday(today)).days // 7
    start = _monday(today) + timedelta(weeks=offset)
    end = start + timedelta(days=6)
    days: dict = {start + timedelta(days=i): [] for i in range(7)}
    entries = PlanEntry.objects.filter(subject_id=subject_id).exclude(status=DECLINED)
    single = list(entries.filter(weekly=False, day__gte=start, day__lte=end))
    weekly = list(entries.filter(weekly=True, day__lte=end))
    names = _names(single + weekly)
    for entry in single:
        days[entry.day].append(_item(entry, names))
    for entry in weekly:
        day = start + timedelta(days=entry.day.weekday())
        if day >= entry.day:
            days[day].append(_item(entry, names))
    _activities(subject_id, start, end, days)
    _calendars(subject_id, start, end, days)
    listed = []
    for day, items in days.items():
        items.sort(key=lambda i: (i["start"] is None, i["start"] or datetime.min.time(), i["title"].lower()))
        timed = []
        for item in items:
            if item.get("start") is None:
                continue
            begin = _minutes(item["start"])
            finish = (
                _minutes(item["end"]) if item.get("end") and _minutes(item["end"]) > begin else begin + DEFAULT_MINUTES
            )
            item["from"], item["to"] = begin, min(finish, 24 * 60)
            timed.append(item)
        _lanes(timed)
        listed.append(
            {
                "day": day,
                "today": day == today,
                "weekday": formats.date_format(day, "l"),
                "short": formats.date_format(day, "D")[:2],
                "number": day.day,
                "label": formats.date_format(day, "j.n."),
                "long": formats.date_format(day, "l, j. F Y"),
                "items": [_shown(i) for i in items],
            }
        )
    now = timezone.localtime()
    return {
        "offset": offset,
        "today": today,
        "title": f"{formats.date_format(start, 'j. F')} – {formats.date_format(end, 'j. F Y')}",
        "week": start.isocalendar().week,
        "days": listed,
        "now": now.hour * 60 + now.minute if offset == 0 else None,
        "first": FIRST_HOUR * 60,
        "last": LAST_HOUR * 60,
        "kinds": [{"key": key, "label": str(label)} for key, label in KINDS],
        "suggested": sum(1 for items in days.values() for i in items if i.get("status") == SUGGESTED),
        "writers": _writers(subject_id),
    }


_PAGE = spa.shell("calendar", gettext_lazy("Calendar"), width="full")


@login_required
def week(request):
    """The calendar is a page of the app (ADR-0162): "?view=day|week|list", "?w=<weeks from now>", "?d=<day>".
    A form posted here acts the same way."""
    ensure_subject(request.user.subject_id)
    if request.method != "POST":
        return _PAGE(request)
    if not act(request, request.POST):
        raise Http404
    return redirect("planner:week")


week.spa_frame = "calendar"  # type: ignore[attr-defined]  # an address of the app (core.spa.routes)


def _writers(subject_id) -> list[dict]:
    """The calendars kindly may write into (ADR-0140), installed on this server: connected or not."""
    from django.urls import reverse

    from sources import registry
    from sources.models import SourceConnection

    from .mirror import WRITERS

    found = []
    for source in WRITERS:
        try:
            adapter = registry.get(source)
        except registry.UnknownSource:
            continue
        connected = SourceConnection.objects.filter(subject_id=subject_id, source=source).exists()
        found.append(
            {"name": str(adapter.short_label), "connected": connected, "url": reverse("sources:detail", args=[source])}
        )
    return found


@login_required
def ics(request, uid):
    """One entry as a file for any calendar app (ADR-0140): no connection needed, nothing follows later.
    Local times with their time zone, so a weekly one stays at its hour across summer time; the note stays
    here."""
    from datetime import UTC
    from zoneinfo import ZoneInfo

    from django.conf import settings
    from django.http import HttpResponse
    from icalendar import Calendar, Event

    entry = get_object_or_404(PlanEntry, uid=uid, subject_id=request.user.subject_id)
    if entry.status in (SUGGESTED, DECLINED):
        raise Http404
    cal = Calendar()
    cal.add("prodid", "-//kindly//calendar//DE")
    cal.add("version", "2.0")
    event = Event()
    event.add("uid", f"{entry.uid}@kindly")
    event.add("dtstamp", timezone.now().astimezone(UTC))
    event.add("summary", E.text(entry).get("title", "–"))
    if entry.start is None:
        event.add("dtstart", entry.day)
        event.add("dtend", entry.day + timedelta(days=1))
        event.add("transp", "TRANSPARENT")
    else:
        local = ZoneInfo(settings.TIME_ZONE)
        begin = datetime.combine(entry.day, entry.start, local)
        finish = (
            datetime.combine(entry.day, entry.end, local) if entry.end else begin + timedelta(minutes=DEFAULT_MINUTES)
        )
        event.add("dtstart", begin)
        event.add("dtend", finish)
    if entry.weekly:
        event.add("rrule", {"freq": "weekly"})
    cal.add_component(event)
    cal.add_missing_timezones()
    response = HttpResponse(cal.to_ical(), content_type="text/calendar; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="kindly-{entry.day.isoformat()}.ics"'
    return response


FIRST_HOUR, LAST_HOUR = 6, 22  # the grid shows at least these hours
DEFAULT_MINUTES = 30  # an entry with a start and no end


def _uuid(value):
    try:
        return uuid.UUID(value)
    except (TypeError, ValueError):
        return None


def _minutes(t) -> int:
    return t.hour * 60 + t.minute


def _lanes(items: list) -> None:
    """Side by side where entries overlap, like a calendar app: each entry
    gets a lane and the number of lanes of its group of overlapping ones."""
    group, group_end = [], -1
    lanes_end: list[int] = []

    def close():
        for item in group:
            item["lanes"] = len(lanes_end)

    for item in sorted(items, key=lambda i: (i["from"], -i["to"])):
        if item["from"] >= group_end and group:
            close()
            group, lanes_end = [], []
        for lane, lane_end in enumerate(lanes_end):
            if lane_end <= item["from"]:
                item["lane"], lanes_end[lane] = lane, item["to"]
                break
        else:
            item["lane"] = len(lanes_end)
            lanes_end.append(item["to"])
        group.append(item)
        group_end = max(group_end, item["to"])
    if group:
        close()


def _item(entry, names: dict) -> dict:
    text = E.text(entry)
    return {
        "uid": entry.uid,
        "title": text.get("title", "–"),
        "note": text.get("note", ""),
        "kind": entry.kind,
        "kind_label": entry.get_kind_display(),
        "start": entry.start,
        "end": entry.end,
        "weekly": entry.weekly,
        "status": entry.status,
        "origin": entry.origin,
        "origin_label": names.get(entry.suggested_by) or entry.get_origin_display(),
        "own": True,
        "editable": entry.status != SUGGESTED,
        "entry_day": entry.day,  # of a routine: its first day
    }


def _names(entries) -> dict:
    """pseudonym -> the name of whoever suggested an entry, as the person
    knows them from sharing."""
    from core.contributions import people_names

    ids = {e.suggested_by for e in entries if e.suggested_by}
    return people_names(ids) if ids else {}


def _activities(subject_id, start, end, days) -> None:
    """The planned activities of "drive and mood" (ADR-0042), shown in the
    week; they are rated on their own page."""
    from mind.activities import listed
    from mind.topics import active

    if not any(t.key == "activation" for t in active(subject_id)):
        return
    for activity in listed(subject_id, start, end):
        days[activity["day"]].append(
            {
                "title": activity["title"],
                "kind": "activity",
                "kind_label": _("Activity"),
                "start": None,
                "end": None,
                "weekly": False,
                "status": activity["status"],
                "own": False,
                "origin": "self",
            }
        )


def _calendars(subject_id, start, end, days) -> None:
    """Appointments from the connected calendars (ADR-0090), read only."""
    from .external import appointments, per_day

    for day, found in per_day(appointments(subject_id, start, end), start, end).items():
        for a in found:
            timed = not a["all_day"] and a["start"].date() == day
            days[day].append(
                {
                    "title": a["title"] or _("(no title)"),
                    "note": "",
                    "place": a["location"],
                    "kind": "calendar",
                    "kind_label": str(a["source_label"]),
                    "start": a["start"].time() if timed else None,
                    "end": a["end"].time() if timed and a["end"].date() == day else None,
                    "weekly": False,
                    "status": "tentative" if a["tentative"] else "planned",
                    "own": False,
                    "origin": "calendar",
                    "free": not a["busy"],
                }
            )
