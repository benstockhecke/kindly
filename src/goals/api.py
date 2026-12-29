"""
The API of goals and self-experiments (ADR-0162, ADR-0055). The logic is the pages' (goals.views: goals_page,
experiments_page, act_goal, act_experiment). Where a goal stands, its trend and what a comparison says are the
product's words and come finished; a goal has no share of the way and no verdict (ADR-0110).
"""

from __future__ import annotations

from datetime import date
from uuid import UUID

from django.http import QueryDict
from ninja import Router, Schema

from core.said import Outcome, outcome

router = Router(tags=["goals"])


class GoalShown(Schema):
    id: int
    name: str
    href: str  # the course of the value
    values: bool  # there are values in the last weeks
    summary: str  # "So far 81,4, target 80 kg. By 24.12.2026."
    trend: str  # "" when reached or too few days
    needed: str  # what the chosen day needs per week; "" without a day
    warning: str  # faster than the usual advice (weight)


class TrialResult(Schema):
    name: str
    measured: bool  # enough days with a value in both phases
    before: str
    during: str
    n_before: int
    n_during: int
    verdict: str
    clear: bool


class TrialShown(Schema):
    """A self-experiment."""

    uid: str
    title: str
    change: str
    when: str  # "03.12.2026–16.12.2026 · day 3 of 14"
    running: bool
    upcoming: bool
    watched: list[str]
    results: list[TrialResult]  # on the page of self-experiments, once it has started


class ConceptChoice(Schema):
    code: str
    name: str
    short: str = ""  # on a chip, without the explanation in brackets


class ConceptGroup(Schema):
    label: str
    items: list[ConceptChoice]


class ConceptChoices(Schema):
    """Values the person recorded lately: quick choices and all of them by area."""

    common: list[ConceptChoice]
    groups: list[ConceptGroup]


class GoalsPage(Schema):
    goals: list[GoalShown]
    experiments: list[TrialShown]  # running or not started yet
    experiments_done: list[TrialShown]
    choices: ConceptChoices


class PresetChoice(Schema):
    key: str
    title: str


class PresetGoal(Schema):
    title: str  # "Sleep better"
    presets: list[PresetChoice]


class PresetChosen(Schema):
    key: str
    title: str
    change: str
    days: int


class TrialsPage(Schema):
    experiments: list[TrialShown]
    choices: ConceptChoices
    preset_goals: list[PresetGoal]
    preset: PresetChosen | None
    ticked: list[str]  # the preset's values
    missing: str  # said when some of them have no entries yet: then the start is in two weeks
    start: date


class GoalIn(Schema):
    concept: str
    target: str  # as typed: "79,5"
    by_date: str = ""


class TrialIn(Schema):
    title: str
    change: str = ""
    outcomes: list[str]
    start: str = ""
    days: str = "14"


def _post(action: str, **fields) -> QueryDict:
    post = QueryDict(mutable=True)
    post["action"] = action
    for key, value in fields.items():
        if isinstance(value, list):
            post.setlist(key, value)
        else:
            post[key] = value
    return post


@router.get("", response=GoalsPage, operation_id="goals_list")
def goals(request):
    from .views import goals_page

    return goals_page(request.user)


@router.post("", response=Outcome, operation_id="goals_set")
def set_goal(request, data: GoalIn):
    """One goal per value: setting it again replaces the target."""
    from .views import act_goal

    act_goal(request, _post("goal", concept=data.concept, target=data.target, by_date=data.by_date))
    return outcome(request)


@router.get("/experiments", response=TrialsPage, operation_id="goals_experiments")
def experiments(request, preset: str = ""):
    from .views import experiments_page

    return experiments_page(request.user, preset)


@router.post("/experiments", response=Outcome, operation_id="goals_experiment_start")
def start_experiment(request, data: TrialIn):
    from .views import act_experiment

    act_experiment(
        request,
        _post(
            "experiment", title=data.title, change=data.change, outcome=data.outcomes, start=data.start, days=data.days
        ),
    )
    return outcome(request)


@router.delete("/experiments/{uid}", response=Outcome, operation_id="goals_experiment_delete")
def drop_experiment(request, uid: UUID):
    from .views import act_experiment

    act_experiment(request, _post("experiment_delete", uid=str(uid)))
    return outcome(request)


@router.delete("/{pk}", response=Outcome, operation_id="goals_delete")
def drop_goal(request, pk: int):
    """Registered after "/experiments": that address is not a goal's number."""
    from .views import act_goal

    act_goal(request, _post("goal_delete", id=str(pk)))
    return outcome(request)
