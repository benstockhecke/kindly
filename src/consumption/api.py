"""
The API of the drinks diary and of "Smoke-free" (ADR-0162, ADR-0124, ADR-0130). The logic is the pages'
(consumption.views: drinks, save_drinks, smoke_free, save_smoking). Calm and without moral: no rating, no
streak, no counter; the person's own course in their own values.
"""

from __future__ import annotations

from datetime import date

from django.http import QueryDict
from ninja import Router, Schema

from core.said import Outcome, outcome

router = Router(tags=["consumption"])


class Glass(Schema):
    key: str
    name: str
    size: str
    count: int


class DrinksWeek(Schema):
    span: str
    text: str  # "120 g of alcohol"; "" without entries


class DrinksEvening(Schema):
    day: str
    grams: str
    fddb: bool  # taken from the food diary, not entered here
    sleep: str  # the night after the evening
    hrv: str
    resting: str


class TryOut(Schema):
    text: str
    href: str


class DrinksDiary(Schema):
    day: date
    today: date
    title: str  # "" for today
    previous: date
    next: date | None
    glasses: list[Glass]
    none: bool  # noted: nothing on this day
    weeks: list[DrinksWeek]
    rows: list[DrinksEvening]
    experiment: TryOut | None
    heavy: bool  # then the page names counselling services, without judging


class DrinksIn(Schema):
    day: str = ""
    glasses: dict[str, int] = {}
    none: bool = False  # nothing on this day


class SmokeFree(Schema):
    today: date
    stop: str  # the stop date as shown; "" when none is set
    values: list[str]  # resting heart rate, night HRV, sleep: since the stop and in the four weeks before
    cravings: str  # of the last two weeks
    experiment: TryOut | None


class SmokingIn(Schema):
    craving: int | None = None  # 0 none to 10 very strong
    cigarettes: int | None = None


class StopIn(Schema):
    day: str


@router.get("/alcohol", response=DrinksDiary, operation_id="consumption_drinks")
def drinks(request, d: str = ""):
    from . import views

    return views.drinks(request.user, d)


@router.put("/alcohol", response=Outcome, operation_id="consumption_drinks_save")
def save_drinks(request, data: DrinksIn):
    """One entry per day in standard glasses; saving again replaces it."""
    from . import views

    post = QueryDict(mutable=True)
    post.update({"day": data.day, **{key: str(n) for key, n in data.glasses.items()}})
    if data.none:
        post["action"] = "none"
    views.save_drinks(request, post)
    return outcome(request)


@router.get("/smokefree", response=SmokeFree, operation_id="consumption_smokefree")
def smokefree(request):
    from . import views

    return views.smoke_free(request.user)


@router.post("/smokefree", response=Outcome, operation_id="consumption_smoking")
def smoking(request, data: SmokingIn):
    from . import views

    post = QueryDict(mutable=True)
    post.update({k: "" if v is None else str(v) for k, v in data.dict().items()})
    views.save_smoking(request, post)
    return outcome(request)


@router.put("/smokefree/stop", response=Outcome, operation_id="consumption_stop")
def stop(request, data: StopIn):
    """The day of the stop; it can also lie in the past."""
    from . import views

    post = QueryDict(mutable=True)
    post.update({"action": "stop", "day": data.day})
    views.save_smoking(request, post)
    return outcome(request)
