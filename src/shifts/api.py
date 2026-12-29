"""
The API of the shift plan (ADR-0162, ADR-0131): three weeks with a shift per day, filling in a rotation, and
sleep and daylight per kind of shift. The logic is the page's (shifts.views: plan, act).
"""

from __future__ import annotations

from datetime import date

from django.http import QueryDict
from ninja import Router, Schema

from core.said import Outcome, outcome

router = Router(tags=["shifts"])


class ShiftDay(Schema):
    day: date
    label: str
    today: bool
    shift: str  # the kind of shift, "" for none
    calendar: bool  # not entered by the person: read from their calendar


class ShiftKind(Schema):
    key: str
    label: str


class ShiftValues(Schema):
    label: str
    days: int
    sleep: str  # the sleep after such a shift, a mean of four months
    sunshine: str


class ShiftPlan(Schema):
    days: list[ShiftDay]
    shifts: list[ShiftKind]
    today: date
    per_shift: list[ShiftValues]


class ShiftsIn(Schema):
    days: dict[str, str]  # {"2026-12-14": "early", "2026-12-15": ""}


class RotationIn(Schema):
    pattern: str  # F early, S late, N night, - off
    start: str = ""
    weeks: int = 4


def _act(request, **fields):
    from .views import act

    post = QueryDict(mutable=True)
    post.update({key: str(value) for key, value in fields.items()})
    act(request, post)
    return outcome(request)


@router.get("", response=ShiftPlan, operation_id="shifts_plan")
def plan(request):
    from . import views

    return views.plan(request.user)


@router.put("", response=Outcome, operation_id="shifts_save")
def save(request, data: ShiftsIn):
    return _act(request, **{f"d-{day}": shift for day, shift in data.days.items()})


@router.post("/rotation", response=Outcome, operation_id="shifts_rotation")
def rotation(request, data: RotationIn):
    return _act(request, action="rotation", pattern=data.pattern, start=data.start, weeks=data.weeks)
