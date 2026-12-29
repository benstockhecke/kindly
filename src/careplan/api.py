"""
The API of the plan (ADR-0162, ADR-0051): the person's tasks (own or suggested), what they can do with them, and
adding one. The logic is the page's (careplan.views: plan, act). What a task is, when, how it went and this
week's amount of a training plan (ADR-0135) are the product's words and come finished.
"""

from __future__ import annotations

from datetime import date
from typing import Literal
from uuid import UUID

from django.http import QueryDict
from ninja import Router, Schema
from ninja.errors import HttpError

from core.said import Outcome, outcome

router = Router(tags=["careplan"])


class SessionFeedback(Schema):
    day: str
    effort: str
    mood: str


class AmountWeek(Schema):
    week: str
    level: int
    why: str


class TaskLink(Schema):
    source: str
    label: str
    status: str = ""  # of a link: "pending", "done", else it was not taken


class PlanTask(Schema):
    uid: str
    kind: Literal["homework", "measure", "training", "questionnaire"]
    title: str
    meta: str  # "Task · 18:00 · from 03.12.2026 · suggested by Dr. Synthetic"
    note: str
    amount: str  # stage C (ADR-0135): what kindly may do (a suggestion) or this week's amount; "" without
    amount_suggested: bool
    reasons: str
    help: str  # the line to help as HTML of the server's template, when the adapting is paused
    adapt_stopped: bool
    exercises: list[str]
    progress: str
    feedback: list[SessionFeedback]
    history: list[AmountWeek]
    replaces: bool  # replaces the plan before; that one ends when the person accepts
    ticked: bool  # done today
    href: str  # where a value is entered or the questionnaire filled in; "" for what is ticked off
    hevy: str  # "": not offered; "none", "pending", "done", "failed"
    hevy_missing: list[str]
    can_keep: bool
    adapt_switch: str  # "on": the person may start the adapting; "off": may stop it; "": neither
    adapt_fixed: list[int] | None  # the bounds a professional set
    links: list[TaskLink]
    link_to: list[TaskLink]
    ask: str | None  # the day of a session without "How was it?"
    ask_day: str


class KeyLabel(Schema):
    key: str
    label: str


class NumberLabel(Schema):
    key: int
    label: str


class CarePlan(Schema):
    suggested: list[PlanTask]
    active: list[PlanTask]
    ended: list[PlanTask]
    moods: list[NumberLabel]
    measurable: list[KeyLabel]
    instruments: list[KeyLabel]
    weekdays: list[NumberLabel]
    today: date
    adapt_allowed: bool
    adapt_bounds: list[int]


class ExerciseIn(Schema):
    name: str
    sets: str = ""
    reps: str = ""
    weight: str = ""


class PlanTaskIn(Schema):
    kind: Literal["homework", "measure", "training", "questionnaire"]
    title: str = ""
    note: str = ""
    weekdays: list[int] = []
    times: list[str] = []
    start: str = ""
    days: str = ""
    concept: str = ""  # measuring
    key: str = ""  # questionnaire
    every: str = ""
    exercises: list[ExerciseIn] = []
    adapt: bool = False
    adapt_low: str = ""
    adapt_high: str = ""


class PlanActionIn(Schema):
    day: str = ""  # feedback
    effort: str = ""
    mood: str = ""
    source: str = ""  # link, unlink
    title: str = ""
    adapt_low: str = ""  # adapt_on
    adapt_high: str = ""


Action = Literal[
    "accept", "decline", "tick", "feedback", "keep", "adapt_on", "adapt_off", "link", "unlink", "hevy", "end", "delete"
]


@router.get("", response=CarePlan, operation_id="careplan_get")
def get(request):
    from .views import plan

    return plan(request)


@router.post("", response=Outcome, operation_id="careplan_add")
def add(request, data: PlanTaskIn):
    from .views import act

    post = QueryDict(mutable=True)
    post.update({"action": "add", "kind": data.kind, "title": data.title, "note": data.note, "start": data.start})
    post.update({"days": data.days, "concept": data.concept, "key": data.key, "every": data.every})
    post.setlist("weekday", [str(n) for n in data.weekdays])
    post.setlist("time", data.times)
    for field, name in (("name", "ex_name"), ("sets", "ex_sets"), ("reps", "ex_reps"), ("weight", "ex_weight")):
        post.setlist(name, [getattr(e, field) for e in data.exercises])
    if data.adapt:
        post.update({"adapt": "on", "adapt_low": data.adapt_low, "adapt_high": data.adapt_high})
    act(request, post)
    return outcome(request)


@router.post("/{uid}/{action}", response=Outcome, operation_id="careplan_act")
def change(request, uid: UUID, action: Action, data: PlanActionIn):
    from .views import act

    post = QueryDict(mutable=True)
    post.update({"action": action, "uid": str(uid), **data.dict()})
    if action == "adapt_on":
        post["adapt"] = "on"
    if not act(request, post):
        raise HttpError(404, "not a task of your own")
    return outcome(request)
