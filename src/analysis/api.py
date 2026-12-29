"""
The analyses for the app (ADR-0162; frontend/src/features/analysis): the overview, one result, an analysis with own
choices, the suggestions, energy and weight. What an analysis says comes in the words of its own templates
(addendum 6), escaped there; the app shows it and draws the charts.
"""

from __future__ import annotations

from typing import Any

from django.urls import reverse
from ninja import Router, Schema
from ninja.errors import HttpError

from core.said import Outcome, Said, outcome

router = Router(tags=["analysis"])


class AnalysisTab(Schema):
    key: str
    name: str
    href: str


class RecoveryItem(Schema):
    name: str
    text: str
    attention: bool
    fresh: bool  # False: no recent values


class SleepToday(Schema):
    text: str
    href: str


class RecoveryToday(Schema):
    courses: str  # where the courses are shown; "" without the normal ranges
    together: str
    items: list[RecoveryItem]
    sleep: SleepToday | None


class Cited(Schema):
    label: str
    url: str


class Suggestion(Schema):
    """A suggestion from research (ADR-0034) with what it rests on."""

    key: str
    title: str
    text: str
    more: str
    evidence: str
    condition: str  # when kindly shows it
    rests: str  # the circumstances in which it does not (ADR-0179)
    sources: list[Cited]


class ConnectionCard(Schema):
    card: str  # HTML of analysis/_connection_card.html: sentence, numbers, strength, the dot plot
    x: str
    y: str
    lag: int


class FoundLink(Schema):
    label: str
    href: str


class TimingLine(Schema):
    kind: str
    text: str
    note: str


class AnalysisPattern(Schema):
    card: str  # HTML of analysis/_pattern_card.html
    explore: str


class RecipeRow(Schema):
    key: str
    name: str
    description: str
    method: str
    sources: list[Cited]
    today: str  # today's result; "" without
    daily: bool
    start: str


class OwnRun(Schema):
    started: str
    name: str
    status: str
    href: str


class AnalysisLinks(Schema):
    advice: str
    energy: str
    trends: str
    enter: str
    sources: str


class AnalysisOverview(Schema):
    tabs: list[AnalysisTab]
    recovery: RecoveryToday | None
    advice: list[Suggestion]
    advice_notes: list[str]  # why suggestions rest now: the person is ill, pregnant … (ADR-0179)
    as_of: str  # HTML: as of when, from which data, whether it is being brought up to date
    state: str  # "cards", "nothing" (looked, nothing held), "first" (looking for the first time), "empty"
    connections: list[ConnectionCard]
    all_found: FoundLink | None
    timing: list[TimingLine]
    patterns: list[AnalysisPattern]
    trends: list[str]  # HTML of analysis/_trend_card.html
    recipes: list[RecipeRow]
    runs: list[OwnRun]
    links: AnalysisLinks


@router.get("", response=AnalysisOverview, operation_id="analysis_overview")
def overview(request):
    from . import views

    return views.overview_data(request)


@router.get("/advice", response=list[Suggestion], operation_id="analysis_advice")
def all_advice(request):
    from . import advice, views

    return [views.advice_row(a) for a in advice.ALL]


class EnergyPage(Schema):
    document: str  # HTML of analysis/_energy_body.html
    has_tab: bool


@router.get("/energy", response=EnergyPage, operation_id="analysis_energy")
def energy(request):
    from . import views

    return views.energy_data(request)


class Opened(Schema):
    """Where the app goes next; "" when it did not work (``said`` says why)."""

    href: str
    said: list[Said]


def _opened(request, tab) -> dict:
    return {"href": reverse("analysis:board", args=[tab.pk]) if tab else "", "said": outcome(request)["said"]}


@router.post("/energy/tab", response=Opened, operation_id="analysis_energy_tab")
def energy_tab(request):
    from . import views

    return _opened(request, views.add_energy_tab(request))


@router.post("/tabs", response=Opened, operation_id="analysis_tab_new")
def tab_new(request):
    from . import views

    return _opened(request, views.new_tab(request))


class FindingIn(Schema):
    x: str
    y: str
    lag: int = 0


@router.post("/tabs/finding", response=Opened, operation_id="analysis_tab_finding")
def tab_finding(request, data: FindingIn):
    from . import views

    tab = views.add_finding(request, data.x, data.y, data.lag)
    if tab is None:
        raise HttpError(404, "not values of yours")
    return _opened(request, tab)


class RecipeField(Schema):
    name: str
    label: str
    feature: bool  # a value to choose; otherwise a number
    help: str
    value: str


class FeatureOption(Schema):
    code: str
    name: str


class RecipeForm(Schema):
    key: str
    name: str
    description: str
    method: str
    sources: list[Cited]
    fields: list[RecipeField]
    features: list[FeatureOption]  # what the person has data for; empty: nothing to analyse yet


@router.get("/recipes/{key}", response=RecipeForm, operation_id="analysis_recipe")
def recipe(request, key: str):
    from . import views

    return views.recipe_form(request.user, key)


class OrderIn(Schema):
    values: dict[str, str]


class Ordered(Schema):
    href: str  # the result's page; "" when something is wrong
    errors: list[str]


@router.post("/recipes/{key}", response=Ordered, operation_id="analysis_order")
def order(request, key: str, data: OrderIn):
    from . import views

    made, errors = views.order(request.user, key, data.values)
    return {"href": reverse("analysis:run", args=[made.pk]) if made else "", "errors": errors}


class RunChart(Schema):
    title: str
    text: str
    attention: bool
    chart: Any  # as the chart library draws it (a band: 7-day average in the normal range)


class RunPage(Schema):
    title: str
    meta: str
    pending: bool  # being worked on: ask again
    before: str  # HTML of analysis/_run_body.html up to the charts
    charts: list[RunChart]
    after: str
    about: str  # HTML of analysis/_run_about.html


@router.get("/runs/{pk}", response=RunPage, operation_id="analysis_run")
def run(request, pk: int):
    from . import views

    return views.run_data(request, pk)


@router.delete("/runs/{pk}", response=Outcome, operation_id="analysis_run_delete")
def run_delete(request, pk: int):
    from django.contrib import messages
    from django.shortcuts import get_object_or_404
    from django.utils.translation import gettext as _

    from .models import AnalysisRun

    get_object_or_404(AnalysisRun, pk=pk, subject_id=request.user.subject_id).delete()
    messages.success(request, _("The analysis is deleted."))
    return outcome(request)


class StrikingSize(Schema):
    value: float
    label: str  # "noticeable change (0.5 SD, default)"


class TrendFound(Schema):
    code: str
    name: str
    days: int  # the period it showed in; 0: all data
    text: str
    watched: bool


class FlatTrends(Schema):
    summary: str
    names: str


class Watched(Schema):
    code: str
    days: int
    name: str = ""


class TrendValue(Schema):
    code: str
    name: str


class TrendArea(Schema):
    area: str
    values: list[TrendValue]


class TrendsPage(Schema):
    tabs: list[AnalysisTab]
    as_of: str  # HTML of analysis/_as_of.html
    state: str  # "cards", "nothing", "first" (looking for the first time), "empty"
    size: float
    sizes: list[StrikingSize]
    cards: list[TrendFound]
    flat: FlatTrends | None
    mine: list[Watched]
    can_add: bool
    options: list[TrendArea]
    periods: list[int]
    first_day: str


@router.get("/trends", response=TrendsPage, operation_id="analysis_trends")
def trends(request):
    from . import views

    return views.trends_data(request)


class WatchedIn(Schema):
    items: list[Watched]


@router.put("/trends", response=WatchedIn, operation_id="analysis_trends_save")
def trends_save(request, data: WatchedIn):
    from . import views

    return {"items": views.save_trends(request.user, [{"code": i.code, "days": i.days} for i in data.items])}


class SizeIn(Schema):
    size: float


@router.put("/trends/size", response=Outcome, operation_id="analysis_trends_size")
def trends_size(request, data: SizeIn):
    from . import views

    if not views.save_striking_size(request.user, data.size):
        raise HttpError(400, "not one of the sizes")
    return outcome(request)


class ChartsIn(Schema):
    config: Any  # as the chart editor builds it; checked by analysis/boards.py: clean


class ChartsOut(Schema):
    config: Any
    data: Any  # as the chart library draws it


@router.post("/charts", response=ChartsOut, operation_id="analysis_charts")
def charts(request, data: ChartsIn):
    """What a configuration of charts shows, without storing it (the trends and exploring)."""
    from . import views

    return views.chart_data(request.user, data.config)


class ChartValue(Schema):
    code: str
    name: str
    about: str  # what the value says, as a tooltip
    area: str


class ChartLimits(Schema):
    charts: int
    values: int
    periods: int


class ChartChoices(Schema):
    """What the chart editor offers, in the person's language (analysis/boards.py: options)."""

    values: list[ChartValue]
    types: dict[str, str]
    transforms: dict[str, str]
    marks: dict[str, str]
    scales: dict[str, str]
    filters: dict[str, str]
    groups: dict[str, str]
    resolutions: dict[str, str]
    ma_windows: list[int]
    presets: dict[str, str]
    limits: ChartLimits


class NamedPeriodOut(Schema):
    key: str
    name: str
    start: str
    end: str
    own: bool  # the person's own: may be deleted
    id: int | None = None


class BoardPage(Schema):
    tabs: list[AnalysisTab]
    id: int
    name: str
    config: Any  # periods and charts as stored, checked (analysis/boards.py: clean)
    options: ChartChoices
    named: list[NamedPeriodOut]


@router.get("/tabs/{pk}", response=BoardPage, operation_id="analysis_tab")
def tab(request, pk: int):
    from . import views

    return views.board_page(request, pk)


@router.get("/tabs/{pk}/charts", response=Any, operation_id="analysis_tab_charts")
def tab_charts(request, pk: int):
    from . import views

    return views.board_charts(request, pk)


@router.put("/tabs/{pk}", response=ChartsOut, operation_id="analysis_tab_save")
def tab_save(request, pk: int, data: ChartsIn):
    from . import views

    return views.save_board(request, pk, data.config)


class TabName(Schema):
    name: str


@router.patch("/tabs/{pk}", response=Outcome, operation_id="analysis_tab_rename")
def tab_rename(request, pk: int, data: TabName):
    from . import views

    if not views.rename_board(request, pk, data.name):
        raise HttpError(400, "a tab needs a name")
    return outcome(request)


@router.delete("/tabs/{pk}", response=Outcome, operation_id="analysis_tab_delete")
def tab_delete(request, pk: int):
    from django.contrib import messages
    from django.utils.translation import gettext as _

    from . import views

    views._board_or_404(request, pk).delete()
    messages.success(request, _("The tab is deleted."))
    return outcome(request)


class ExplorePage(Schema):
    tabs: list[AnalysisTab]
    options: ChartChoices
    max_window: int  # the longest moving average, in days
    first_day: str
    named: list[NamedPeriodOut]


@router.get("/explore", response=ExplorePage, operation_id="analysis_explore")
def explore(request):
    from . import views

    return views.explore_page(request)


class ExploreSave(Schema):
    config: Any
    name: str = ""


class Kept(Schema):
    href: str  # the new tab; "" when it could not be kept
    error: str


@router.post("/explore/tab", response=Kept, operation_id="analysis_explore_save")
def explore_save(request, data: ExploreSave):
    from . import views

    made, error = views.save_exploration(request.user, data.config, data.name)
    return {"href": reverse("analysis:board", args=[made.pk]) if made else "", "error": str(error)}


class PeriodIn(Schema):
    name: str
    start: str
    end: str


class NamedPeriods(Schema):
    named: list[NamedPeriodOut]
    error: str = ""


@router.post("/periods", response=NamedPeriods, operation_id="analysis_period_add")
def period_add(request, data: PeriodIn):
    from . import views

    named, error = views.add_period(request.user, data.name, data.start, data.end)
    if named is None:
        raise HttpError(400, "a period needs a name, a first and a last day")
    return {"named": named, "error": str(error)}


@router.delete("/periods/{pk}", response=NamedPeriods, operation_id="analysis_period_delete")
def period_delete(request, pk: int):
    from . import views

    return {"named": views.delete_period(request.user, pk)}
