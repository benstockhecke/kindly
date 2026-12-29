"""
The API of the glucose course (ADR-0162, ADR-0133): the last two weeks next to sleep, training and meals, and the
person's own target range. The logic is the page's (glucose.views: course, save_target). A display of the
person's own values: no advice on insulin, no warnings, no forecasts.
"""

from __future__ import annotations

from typing import Literal

from django.http import QueryDict
from ninja import Router, Schema
from ninja.errors import HttpError

from core.said import Outcome, outcome

router = Router(tags=["glucose"])


class GlucoseDay(Schema):
    day: str
    mean: str
    range: str  # lowest to highest
    inside: str  # share of values in the person's own range
    sleep: str
    training: str
    energy: str


class GlucoseCourse(Schema):
    rows: list[GlucoseDay]
    low: str  # the person's own target range in mg/dL; "" when none is set
    high: str
    shown: list[Literal["sleep", "training", "energy"]]  # only columns with at least one value


class GlucoseRange(Schema):
    low: str
    high: str


def _on(request) -> None:
    from core.modules import active

    if "glucose" not in active(request.user):
        raise HttpError(404, "the module is off")


@router.get("", response=GlucoseCourse, operation_id="glucose_course")
def course(request):
    from . import views

    _on(request)
    return views.course(request.user)


@router.put("/range", response=Outcome, operation_id="glucose_range")
def target(request, data: GlucoseRange):
    """The range as set by the person or their diabetes team; kindly only counts the share of values inside it."""
    from .views import save_target

    _on(request)
    post = QueryDict(mutable=True)
    post.update(data.dict())
    save_target(request, post)
    return outcome(request)
