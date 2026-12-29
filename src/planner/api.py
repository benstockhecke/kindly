"""
The API of the calendar (ADR-0162, ADR-0045): one week with its entries, and what the person can do with their
own. The logic is the page's (planner.views: week_data, act). The app lays the week out as a list, a week grid
or one day; where an entry sits beside overlapping ones comes from here.
"""

from __future__ import annotations

from datetime import date
from typing import Literal
from uuid import UUID

from django.http import QueryDict
from ninja import Router, Schema
from ninja.errors import HttpError

from core.said import Outcome, outcome

router = Router(tags=["calendar"])


class CalendarItem(Schema):
    uid: str | None  # of the person's own entries; activities and appointments of other calendars have none
    title: str
    note: str
    kind: str
    meta: str  # "Appointment · weekly · suggested by Dr. Synthetic"
    time: str  # "09:00–10:00", "09:00" or ""
    start: str
    end: str
    weekly: bool
    status: str
    own: bool
    editable: bool
    entry_day: date | None  # the entry's own day (a routine: its first)
    ics: str  # the entry as a file for any calendar app; "" where there is none
    rate: str  # a planned activity is rated on its own page
    begin: int | None  # minutes of the day, for the grid; None without a time
    finish: int | None
    lane: int
    lanes: int


class CalendarDay(Schema):
    day: date
    today: bool
    weekday: str
    short: str
    number: int
    label: str
    long: str
    items: list[CalendarItem]


class CalendarKind(Schema):
    key: str
    label: str


class CalendarWriter(Schema):
    """Another calendar kindly may write into (ADR-0140)."""

    name: str
    connected: bool
    url: str


class CalendarWeek(Schema):
    offset: int  # weeks from this one
    today: date
    title: str
    week: int
    days: list[CalendarDay]
    now: int | None  # minutes of the day, in this week
    first: int  # the grid shows at least these minutes of the day
    last: int
    kinds: list[CalendarKind]
    suggested: int
    writers: list[CalendarWriter]


class CalendarEntryIn(Schema):
    title: str
    kind: str = "other"
    day: str
    start: str = ""
    end: str = ""
    weekly: bool = False
    note: str = ""


class CalendarMoveIn(Schema):
    from_day: str  # the day it was shown on
    day: str
    start: str


def _fields(data: CalendarEntryIn, **more) -> QueryDict:
    post = QueryDict(mutable=True)
    post.update({**data.dict(), "weekly": "on" if data.weekly else "", **more})
    return post


def _run(request, post):
    from .views import act

    if not act(request, post):
        raise HttpError(404, "not an entry of your own")
    return outcome(request)


@router.get("", response=CalendarWeek, operation_id="calendar_week")
def week(request, w: int = 0, d: date | None = None):
    """The week ``w`` weeks from now, or the week of the day ``d``."""
    from .views import week_data

    return week_data(request.user, w, d)


class LoadRule(Schema):
    start: str
    why: str
    by: Literal["person", "assistant", "planner"]
    at: str


class LoadRulesOut(Schema):
    rules: list[LoadRule]
    most: int


class LoadRulesIn(Schema):
    add: list[str] = []
    remove: list[str] = []


def _load_rules(found: list[dict]) -> dict:
    from . import routines

    return {
        "rules": [
            {"start": r["start"], "why": r.get("why") or "", "by": r.get("by") or "person", "at": r.get("at") or ""}
            for r in found
        ],
        "most": routines.MOST,
    }


@router.get("/load-rules", response=LoadRulesOut, operation_id="calendar_load_rules")
def load_rules(request):
    """Beginnings of titles whose appointments never count as load (request, 2026-12-20."""
    from . import routines

    return _load_rules(routines.rules(request.user.subject_id))


@router.post("/load-rules", response=LoadRulesOut, operation_id="calendar_change_load_rules")
def change_load_rules(request, data: LoadRulesIn):
    """The person adds or takes out beginnings ("Ich muss auch die Möglichkeit haben die Liste zu ändern")."""
    from . import routines

    return _load_rules(routines.change(request.user.subject_id, data.add[:20], data.remove[:20], by="person")["rules"])


@router.post("", response=Outcome, operation_id="calendar_add")
def add(request, data: CalendarEntryIn):
    return _run(request, _fields(data, action="add"))


@router.put("/{uid}", response=Outcome, operation_id="calendar_edit")
def edit(request, uid: UUID, data: CalendarEntryIn):
    return _run(request, _fields(data, action="edit", uid=str(uid)))


@router.post("/{uid}/move", response=Outcome, operation_id="calendar_move")
def move(request, uid: UUID, data: CalendarMoveIn):
    """Dragged in the grid: the same length at the new place; a routine moves by the days it was dragged."""
    post = QueryDict(mutable=True)
    post.update({"action": "move", "uid": str(uid), **data.dict()})
    return _run(request, post)


@router.post("/{uid}/{action}", response=Outcome, operation_id="calendar_act")
def change(request, uid: UUID, action: Literal["accept", "decline", "done", "skipped", "delete"]):
    post = QueryDict(mutable=True)
    post.update({"action": action, "uid": str(uid)})
    return _run(request, post)
