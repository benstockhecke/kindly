"""
The API of the reminders (ADR-0162): marking an occurrence done, as the widget "Today" of the start page does.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from ninja import Router, Schema
from ninja.errors import HttpError

from core.said import Outcome, outcome

router = Router(tags=["reminders"])


class Settled(Schema):
    uid: str
    day: date
    time: str  # "08:00", one of the reminder's times
    state: Literal["done", "dismissed"] = "done"  # "dismissed": not today


class Done(Schema):
    done: bool


@router.post("/done", response=Done, operation_id="reminders_done")
def done(request, data: Settled):
    """The occurrence is done; what belongs to it happens too (a medication is recorded as taken)."""
    from .views import settle

    if not settle(request.user.subject_id, data.uid, data.day, data.time, data.state):
        raise HttpError(404, "not a reminder of your own at this time")
    return {"done": True}


class ReminderRow(Schema):
    uid: str
    title: str
    times: list[str]
    days: str  # "Mo, We" or "every day", in words
    by_email: bool  # the email never says what it is about
    active: bool
    own: bool  # set here; otherwise it belongs to a medication, a task ... and is changed there
    url: str


class Due(Schema):
    uid: str
    day: date
    time: str
    title: str
    url: str
    state: Literal["open", "done", "dismissed"]


class KindChoice(Schema):
    key: str
    label: str


class Weekday(Schema):
    day: int  # 0 Monday to 6 Sunday
    label: str


class Reminders(Schema):
    rows: list[ReminderRow]
    today: list[Due]
    kinds: list[KindChoice]
    weekdays: list[Weekday]


class NewReminder(Schema):
    kind: str
    title: str = ""  # for an own reminder; stored encrypted
    times: list[str]
    weekdays: list[int] = []  # none: every day
    email: bool = False


def _act(request, fields: dict, lists: dict | None = None):
    from django.http import QueryDict

    from .views import act

    post = QueryDict(mutable=True)
    for key, value in fields.items():
        post[key] = value
    for key, values in (lists or {}).items():
        post.setlist(key, values)
    if not act(request, post):
        raise HttpError(404, "not a reminder of your own")
    return outcome(request)


@router.get("", response=Reminders, operation_id="reminders_list")
def listing(request):
    from .views import overview

    return overview(request.user.subject_id)


@router.post("", response=Outcome, operation_id="reminders_add")
def add(request, data: NewReminder):
    fields = {"action": "add", "kind": data.kind, "title": data.title, "email": "on" if data.email else ""}
    return _act(request, fields, {"time": data.times, "weekday": [str(d) for d in data.weekdays]})


@router.post("/{uid}/{action}", response=Outcome, operation_id="reminders_change")
def change(request, uid: str, action: Literal["toggle", "email", "delete"]):
    """Pause or resume, also by email or not, or delete one of the person's reminders."""
    return _act(request, {"action": action, "uid": uid})
