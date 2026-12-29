"""
The API of the recovery plan (ADR-0162, ADR-0132): a short entry a day and the person's plan for risky moments.
The logic is the pages' (recovery.views: overview, note, plan_sections, save_plan). Described as it was: no
forecast, no rating; the plan is stored encrypted and sent to nobody.
"""

from __future__ import annotations

from django.http import QueryDict
from ninja import Router, Schema
from ninja.errors import HttpError

from core.said import Outcome, outcome

router = Router(tags=["recovery"])


class CravingChoice(Schema):
    value: int
    label: str


class RecoveryDay(Schema):
    day: str
    text: str


class Recovery(Schema):
    cravings: list[CravingChoice]
    has_plan: bool
    course: list[RecoveryDay]


class RecoveryNote(Schema):
    used: bool | None = None
    craving: int | None = None  # 0 none to 5 very strong


class RecoverySection(Schema):
    key: str
    label: str
    value: str


class RecoveryPlanIn(Schema):
    sections: dict[str, str]


def _on(request) -> None:
    from core.modules import active

    if "recovery" not in active(request.user):
        raise HttpError(404, "the module is off")


@router.get("", response=Recovery, operation_id="recovery_overview")
def overview(request):
    from . import views

    _on(request)
    return views.overview(request.user)


@router.post("", response=Outcome, operation_id="recovery_note")
def note(request, data: RecoveryNote):
    from . import views

    _on(request)
    post = QueryDict(mutable=True)
    if data.used is not None:
        post["used"] = "1" if data.used else "0"
    if data.craving is not None:
        post["craving"] = str(data.craving)
    views.note(request, post)
    return outcome(request)


@router.get("/plan", response=list[RecoverySection], operation_id="recovery_plan")
def plan(request):
    from . import views

    _on(request)
    return views.plan_sections(request.user)


@router.put("/plan", response=Outcome, operation_id="recovery_plan_save")
def save_plan(request, data: RecoveryPlanIn):
    from . import views

    _on(request)
    post = QueryDict(mutable=True)
    post.update(data.sections)
    views.save_plan(request, post)
    return outcome(request)
