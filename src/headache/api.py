"""
The API of the headache diary (ADR-0162, ADR-0125): the attacks of a day, the months, the last two weeks, and
noting or removing an attack. The logic is the page's (headache.views: diary, act). No assessment, no forecast:
what is said about sleep, stress or weather around the attacks is a pattern in the person's own data.
"""

from __future__ import annotations

from datetime import date

from django.http import QueryDict
from ninja import Router, Schema

from core.said import Outcome, outcome

router = Router(tags=["headache"])


class HeadacheChoice(Schema):
    key: str
    label: str


class HeadacheMonth(Schema):
    month: str
    attacks: int
    days: int  # days with headache
    acute_days: int  # days with acute medication, as doctors ask
    strength: str


class HeadacheRecent(Schema):
    day: str
    text: str


class HeadacheDiary(Schema):
    day: date
    today: date
    day_title: str  # "" for today
    attacks: list[str]  # of the chosen day, in the order entered
    free: bool  # the chosen day is noted as free of headache (an explicit zero for the analyses)
    kinds: list[HeadacheChoice]
    symptoms: list[HeadacheChoice]
    effects: list[HeadacheChoice]
    meds: list[HeadacheChoice]  # the person's medications taken when needed
    months: list[HeadacheMonth]
    recent: list[HeadacheRecent]
    hints: list[str]  # empty unless the medical part is switched on and there are enough days


class AttackIn(Schema):
    day: str = ""
    start: str = ""
    hours: str = ""
    strength: str = ""
    kind: str = "unsure"
    symptoms: list[str] = []
    med: str = ""
    effect: str = ""


@router.get("", response=HeadacheDiary, operation_id="headache_diary")
def diary(request, d: str = ""):
    from . import views

    return views.diary(request.user, d)


@router.post("", response=Outcome, operation_id="headache_add")
def add(request, data: AttackIn):
    from .views import act

    post = QueryDict(mutable=True)
    post.update({k: v for k, v in data.dict().items() if k != "symptoms"})
    post.setlist("symptom", data.symptoms)
    act(request, post)
    return outcome(request)


class HeadacheFreeIn(Schema):
    day: str = ""
    free: bool = True


@router.post("/free", response=Outcome, operation_id="headache_free")
def free(request, data: HeadacheFreeIn):
    """The day without headache, or taken back: an explicit zero, so that the analyses can tell "no headache" from
    "nothing noted" (ADR-0165)."""
    from .views import act

    post = QueryDict(mutable=True)
    post.update({"action": "free" if data.free else "not_free", "day": data.day})
    act(request, post)
    return outcome(request)


@router.delete("/{day}/{index}", response=Outcome, operation_id="headache_remove")
def remove(request, day: date, index: int):
    from .views import act

    post = QueryDict(mutable=True)
    post.update({"action": "remove", "day": day.isoformat(), "index": str(index)})
    act(request, post)
    return outcome(request)
