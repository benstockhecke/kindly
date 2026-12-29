"""
The API of acute illness (ADR-0162, ADR-0164): the page, the symptoms of a day, a temperature, starting and ending a
phase. The logic is the page's (illness.views: page, act). No diagnosis; the hints when to see a doctor follow fixed
thresholds.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from django.http import QueryDict
from ninja import Router, Schema

from core.said import Outcome, outcome

router = Router(tags=["illness"])


class IllnessChoice(Schema):
    key: str
    label: str


class IllnessGroup(Schema):
    key: str
    label: str
    symptoms: list[IllnessChoice]


class IllnessPhase(Schema):
    start: date
    end: date | None
    open: bool
    title: str


class IllnessEntry(Schema):
    symptoms: dict[str, int]
    tests: list[str]


class IllnessTemperature(Schema):
    text: str
    fever: bool


class IllnessLevel(Schema):
    key: str
    label: str
    level: int


class IllnessDay(Schema):
    day: str
    groups: list[IllnessLevel]
    temperature: str


class IllnessRecord(Schema):
    """One entry of the course, to change or delete: symptoms at a time, or a temperature."""

    kind: Literal["symptoms", "temperature"]
    id: str  # "": a temperature from a device, not to change here
    day: date
    label: str  # "Sa 12.12."
    at: str  # "08:30"; "" without a time
    text: str
    fever: bool
    value: str  # a temperature as typed, to change it


class Illness(Schema):
    today: date
    day: date
    day_title: str  # "" for today
    phase: IllnessPhase | None  # the open one, or the one the chosen day lies in
    groups: list[IllnessGroup]
    levels: list[IllnessChoice]
    tests: list[IllnessChoice]
    entry: IllnessEntry  # the entry being changed, else empty
    editing: str  # the id of the entry being changed; ""
    time: str  # the time the form offers: now today, else empty
    suggested: list[str]  # groups of the last day noted in the phase, when the chosen day has none
    temperatures: list[IllnessTemperature]  # of the chosen day
    course: list[IllnessDay]  # the days of the phase
    records: list[IllnessRecord]  # every entry of the phase, newest first
    past: list[str]  # ended phases of the last year
    warnings: list[str]  # when to see a doctor, as sentences


class IllnessSymptomsIn(Schema):
    day: str = ""
    time: str = ""  # "HH:MM"; "" without a time
    entry: str = ""  # the entry it replaces
    symptoms: dict[str, int] = {}
    tests: list[str] = []


class IllnessTemperatureIn(Schema):
    day: str = ""
    time: str = ""
    temperature: str = ""
    replace: str = ""  # a temperature entered before that this one replaces


class IllnessPhaseIn(Schema):
    action: str  # "start", "end", "reopen", "remove"
    day: str = ""
    start: str = ""  # the phase to remove


def _act(request, values: dict, lists: dict | None = None):
    from .views import act

    post = QueryDict(mutable=True)
    post.update({k: str(v) for k, v in values.items()})
    for key, items in (lists or {}).items():
        post.setlist(key, items)
    act(request, post)
    return outcome(request)


@router.get("", response=Illness, operation_id="illness_page")
def page(request, d: str = "", e: str = ""):
    from . import views

    return views.page(request.user, d, e)


@router.post("/day", response=Outcome, operation_id="illness_day")
def day(request, data: IllnessSymptomsIn):
    levels = {f"level_{k}": v for k, v in data.symptoms.items()}
    return _act(
        request,
        {"action": "day", "day": data.day, "time": data.time, "entry": data.entry, **levels},
        {"symptom": list(data.symptoms), "test": data.tests},
    )


@router.delete("/entry/{entry}", response=Outcome, operation_id="illness_remove")
def remove(request, entry: str, kind: str = "symptoms"):
    """An entry deleted: symptoms, or a temperature entered by hand."""
    action = "remove_temperature" if kind == "temperature" else "remove_entry"
    return _act(request, {"action": action, "entry": entry})


@router.post("/temperature", response=Outcome, operation_id="illness_temperature")
def temperature(request, data: IllnessTemperatureIn):
    return _act(request, {"action": "temperature", **data.dict()})


@router.post("/phase", response=Outcome, operation_id="illness_phase")
def phase(request, data: IllnessPhaseIn):
    if data.action not in ("start", "end", "reopen", "remove"):
        return outcome(request)
    return _act(request, data.dict())
