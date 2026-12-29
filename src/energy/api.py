"""
The API of "Energy and strain" (ADR-0162, ADR-0129): one tap for the energy right now, the last two weeks, the
days after big strain, the person's own heart rate limit. The logic is the page's (energy.views: pacing, act).
Described as it was: no forecast, and kindly suggests no limit.
"""

from __future__ import annotations

from django.http import QueryDict
from ninja import Router, Schema

from core.said import Outcome, outcome

router = Router(tags=["energy"])


class EnergyLevel(Schema):
    value: int
    label: str


class EnergyDay(Schema):
    day: str
    steps: str
    above: str  # minutes above the person's own heart rate limit
    energy: str
    mood: str


class EnergyPacing(Schema):
    levels: list[EnergyLevel]
    hint: bool  # yesterday was a day of big strain, and after such days the energy was often lower
    limit: int | None  # the person's own heart rate limit; None when none is set
    rows: list[EnergyDay]
    after: list[str]  # the days after big strain, as they were


class EnergyNow(Schema):
    energy: int  # one of the five steps: 0, 25, 50, 75, 100


class EnergyLimit(Schema):
    limit: int  # beats per minute, 60 to 200


def _act(request, **fields):
    from .views import act

    post = QueryDict(mutable=True)
    post.update({key: str(value) for key, value in fields.items()})
    act(request, post)
    return outcome(request)


@router.get("", response=EnergyPacing, operation_id="energy_pacing")
def pacing(request):
    from . import views

    return views.pacing(request.user)


@router.post("", response=Outcome, operation_id="energy_now")
def now(request, data: EnergyNow):
    """One tap is enough: it goes into the diary."""
    return _act(request, energy=data.energy)


@router.put("/limit", response=Outcome, operation_id="energy_limit")
def limit(request, data: EnergyLimit):
    return _act(request, action="limit", limit=data.limit)
