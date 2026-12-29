"""
The API of women's health (ADR-0162, ADR-0053, ADR-0062): the cycle and pregnancy page and the menopause page
with its three tabs. The logic is the pages' (women.views: page_data, save_settings, save_day, suggest_strength,
into_calendar). What stands there about the cycle, the pregnancy or a comparison are the product's words: an
estimate from the person's entries, no method of contraception, no assessment.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from django.http import QueryDict
from ninja import Router, Schema
from ninja.errors import HttpError

from core.said import Outcome, outcome

router = Router(tags=["women"])


class WomenChoice(Schema):
    key: str
    label: str


class WomenLevel(Schema):
    value: int
    label: str


class WomenTab(Schema):
    key: str
    label: str
    icon: str


class WomenEntry(Schema):
    bleeding: int | None
    cramps: int | None
    symptoms: list[str]
    bbt: str
    bbt_disturbed: bool  # fever or ill that day (ADR-0164): the basal temperature is likely off
    lh: int | None
    hot_flushes: int | None
    night_sweats: int | None
    hot_flush_severity: int | None
    hot_flush_bother: int | None
    triggers: list[str]


class CycleInfo(Schema):
    known: bool  # there is at least one period entered
    lines: list[str]


class WomenMonthLink(Schema):
    month: str
    name: str


class WomenWeekday(Schema):
    short: str
    long: str


class WomenMonthDay(Schema):
    day: date
    label: str
    inside: bool
    today: bool
    future: bool
    state: Literal["period", "spotting", ""]
    predicted: bool  # an expected period, from the person's cycles
    marks: bool  # entries other than bleeding


class WomenCalendar(Schema):
    title: str
    month: str
    chosen: bool  # a month was asked for
    previous: WomenMonthLink
    following: WomenMonthLink
    weekdays: list[WomenWeekday]
    weeks: list[list[WomenMonthDay]]


class PrenatalCheckup(Schema):
    label: str
    span: str
    now: bool
    past: bool
    day: date


class PregnancyInfo(Schema):
    title: str  # "Week 23+4 · 2. trimester"
    left: str
    checkups: list[PrenatalCheckup]


class AfterBirth(Schema):
    title: str
    childbed: bool


class TriggerDays(Schema):
    """Hot flushes per day on days with a possible trigger and on days without; in brackets the number of days."""

    label: str
    on_days: str
    other_days: str


class SinceMedRow(Schema):
    text: str
    verdict: str
    clear: bool


class SinceMed(Schema):
    title: str
    rows: list[SinceMedRow]


class WomenPreset(Schema):
    label: str
    href: str


class MenopauseInsight(Schema):
    trigger_days: list[TriggerDays]
    since_meds: list[SinceMed]
    presets: list[WomenPreset]


class QuestionnaireReminder(Schema):
    key: str
    name: str
    on: bool


class MenopauseBody(Schema):
    strength: str  # "" without trainings from a connected source
    pressure: str  # "" without measurements in the last 30 days
    lab: list[str]
    lab_on: bool
    strength_offer: bool
    reminders: list[QuestionnaireReminder]


class WomenPage(Schema):
    phase: Literal["cycle", "trying", "pregnant", "postpartum", "menopause"]
    phases: list[WomenChoice]
    due: date | None
    birth: date | None
    day: date
    today: date
    day_title: str
    tab: Literal["today", "insight", "body"]
    tabs: list[WomenTab]
    entry: WomenEntry
    bleeding_levels: list[WomenLevel]
    cramp_levels: list[WomenLevel]
    symptoms: list[WomenChoice]
    triggers: list[WomenChoice]
    cycle: CycleInfo | None
    calendar: WomenCalendar | None
    pregnancy: PregnancyInfo | None
    after: AfterBirth | None
    last_bleeding: str
    insight: MenopauseInsight | None
    body: MenopauseBody | None


class WomenSettingsIn(Schema):
    phase: str
    due: str = ""
    lmp: str = ""  # the first day of the last period, when the due date is not known
    birth: str = ""


class WomenDayIn(Schema):
    day: str = ""
    bleeding: int | None = None
    cramps: int | None = None
    symptoms: list[str] = []
    bbt: str = ""
    lh: int | None = None
    hot_flushes: int | None = None
    night_sweats: int | None = None
    hot_flush_severity: int | None = None
    hot_flush_bother: int | None = None
    triggers: list[str] = []


class WomenCalendarIn(Schema):
    day: str
    label: str


def _on(request) -> None:
    if not request.user.womens_health:
        raise HttpError(404, "women's health is off")


def _post(**fields) -> QueryDict:
    post = QueryDict(mutable=True)
    for key, value in fields.items():
        if isinstance(value, list):
            post.setlist(key, value)
        elif value is not None:
            post[key] = str(value)
    return post


@router.get("", response=WomenPage, operation_id="women_page")
def page(request, page: Literal["cycle", "menopause"] = "cycle", d: str = "", m: str = "", tab: str = ""):
    from . import views

    _on(request)
    found = views.page_data(request.user, page == "menopause", d, m, tab)
    if found is None:
        raise HttpError(404, "not a page of yours")
    return found


@router.put("/settings", response=Outcome, operation_id="women_settings")
def settings(request, data: WomenSettingsIn):
    """The phase of life; only the person sees it, and it is stored encrypted."""
    from . import views

    _on(request)
    views.save_settings(request, _post(**data.dict()))
    return outcome(request)


@router.put("/day", response=Outcome, operation_id="women_day")
def day(request, data: WomenDayIn):
    from . import views

    _on(request)
    fields = data.dict()
    views.save_day(request, _post(symptom=fields.pop("symptoms"), trigger=fields.pop("triggers"), **fields))
    return outcome(request)


@router.post("/strength", response=Outcome, operation_id="women_strength")
def strength(request):
    """Strength training on two days a week as a suggestion in the week plan: never a duty."""
    from . import views

    _on(request)
    views.suggest_strength(request)
    return outcome(request)


@router.post("/calendar", response=Outcome, operation_id="women_calendar")
def calendar(request, data: WomenCalendarIn):
    from . import views

    _on(request)
    views.into_calendar(request, _post(day=data.day, label=data.label))
    return outcome(request)
