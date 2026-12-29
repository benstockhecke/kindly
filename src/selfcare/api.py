"""
The API of self-care (ADR-0162, ADR-0068): check-ups, blood pressure, men's health, the sleep diary. The logic is
the pages' (selfcare.views: checkups_data, act_checkups, pressure_data, save_pressure, men_data, save_men,
sleep_data, save_sleep). What stands where a number means something comes as the product's words; kindly does
not judge the person's health.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from django.http import QueryDict
from ninja import Router, Schema

from core.said import Outcome, outcome

router = Router(tags=["selfcare"])


class Checkup(Schema):
    key: str
    title: str
    text: str
    who: str  # "women" or "men" where both are shown; else ""
    state: Literal["due", "soon", "ok", "once_done"]
    said: str  # "last on 3.3.2024 · next in March 2027"
    plannable: bool  # due or due soon: a reminder to make the appointment can go into the calendar


class Checkups(Schema):
    age: int | None  # None: the year of birth is not known yet
    lead: str
    checks: list[Checkup]
    vaccines: list[Checkup]
    today: date


class CheckupDay(Schema):
    day: str = ""


class BirthYear(Schema):
    year: int


class PresetLink(Schema):
    label: str
    href: str


class PressureDay(Schema):
    day: str
    morning: str
    evening: str


class PressureWeek(Schema):
    span: str
    value: str
    readings: str


class Pressure(Schema):
    today: date
    slot: Literal["morning", "evening"]
    average: str  # "128/82" of the last seven days; "" without readings
    average_note: str
    morning: str
    evening: str
    days: list[PressureDay]
    weeks: list[PressureWeek]
    presets: list[PresetLink]
    threshold: bool  # whether the guidelines' threshold is said next to the average (a medical part)


class PressureIn(Schema):
    slot: str = "morning"
    day: str = ""
    sys1: str = ""
    dia1: str = ""
    sys2: str = ""
    dia2: str = ""


class SelfcareWord(Schema):
    key: str
    label: str


class SelfcareLevel(Schema):
    value: int
    label: str


class MenDay(Schema):
    day: date
    today: date
    title: str
    nocturia: int | None
    desire: int | None
    erection: int | None
    chosen: list[str]
    complaints: list[SelfcareWord]
    levels: list[SelfcareLevel]
    prostate: bool  # the module "men" is on
    sexuality: bool
    nights: str  # the last four weeks in words
    often: str
    entered: str  # "" when nothing was entered yet
    presets: list[PresetLink]
    checkups: bool


class MenIn(Schema):
    day: str = ""
    nocturia: int | None = None
    desire: int | None = None
    erection: int | None = None
    complaints: list[str] = []


class SleepNight(Schema):
    day: date
    label: str
    text: str


class SleepDiary(Schema):
    day: date
    today: date
    title: str  # "" for last night
    bed: str
    wake: str
    up: str
    latency: int | None
    awake: int | None
    quality: int | None
    qualities: list[SelfcareLevel]
    efficiency: int | None  # percent of the time in bed asleep, over two weeks
    asleep: str
    regular: str
    entered: str
    rows: list[SleepNight]
    steps_note: str  # "" or why the steps do not all fit now (shifts, the weeks after a birth; ADR-0179)
    presets: list[PresetLink]


class SleepIn(Schema):
    day: str = ""
    bed: str = ""
    wake: str = ""
    up: str = ""
    latency: int | None = None
    awake: int | None = None
    quality: int | None = None


def _post(**fields) -> QueryDict:
    post = QueryDict(mutable=True)
    for key, value in fields.items():
        if isinstance(value, list):
            post.setlist(key, value)
        elif value is not None:
            post[key] = str(value)
    return post


@router.get("/checkups", response=Checkups, operation_id="selfcare_checkups")
def checkups(request):
    from . import views

    return views.checkups_data(request.user)


@router.put("/checkups/birth-year", response=Outcome, operation_id="selfcare_birth_year")
def birth_year(request, data: BirthYear):
    """The year of birth, so that the check-ups for the person's age are shown; the same as in the profile."""
    from . import views

    views.act_checkups(request, _post(action="birth_year", birth_year=data.year))
    return outcome(request)


@router.post("/checkups/{key}/{action}", response=Outcome, operation_id="selfcare_checkup")
def checkup(request, key: str, action: Literal["done", "calendar"], data: CheckupDay):
    """ "done": the check-up was done on that day; "calendar": a reminder to make the appointment."""
    from . import views

    views.act_checkups(request, _post(action=action, key=key, day=data.day))
    return outcome(request)


@router.get("/pressure", response=Pressure, operation_id="selfcare_pressure")
def pressure(request):
    from . import views

    return views.pressure_data(request.user)


@router.post("/pressure", response=Outcome, operation_id="selfcare_pressure_save")
def save_pressure(request, data: PressureIn):
    from . import views

    views.save_pressure(request, _post(**data.dict()))
    return outcome(request)


@router.get("/men", response=MenDay, operation_id="selfcare_men")
def men(request, d: str = ""):
    from . import views

    return views.men_data(request.user, d)


@router.put("/men", response=Outcome, operation_id="selfcare_men_save")
def save_men(request, data: MenIn):
    from . import views

    views.save_men(
        request,
        _post(
            day=data.day, nocturia=data.nocturia, desire=data.desire, erection=data.erection, complaint=data.complaints
        ),
    )
    return outcome(request)


@router.get("/sleep", response=SleepDiary, operation_id="selfcare_sleep")
def sleep(request, d: str = ""):
    from . import views

    return views.sleep_data(request.user, d)


@router.put("/sleep", response=Outcome, operation_id="selfcare_sleep_save")
def save_sleep(request, data: SleepIn):
    from . import views

    views.save_sleep(request, _post(**data.dict()))
    return outcome(request)
