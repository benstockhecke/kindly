"""
The API of the questionnaires (ADR-0162): the list with the last score, the questions of one, storing the
answers, and the result. The logic is the pages' (questionnaires.views: overview, form, answer, outcome_of,
remind). A questionnaire is no diagnosis; what the result says about a change are the product's words.
"""

from __future__ import annotations

from datetime import date

from ninja import Router, Schema
from ninja.errors import HttpError

from core.said import Outcome, outcome

router = Router(tags=["questionnaires"])


class Score(Schema):
    day: date
    score: int
    band: str  # the range in words; "" where the severity is not shown (ADR-0145)


class QuestionnaireRow(Schema):
    key: str
    title: str
    last: Score | None
    every: int | None  # reminded every so many days


class Questionnaires(Schema):
    rows: list[QuestionnaireRow]
    intervals: list[int]


class Option(Schema):
    value: int
    label: str


class Item(Schema):
    key: str
    text: str
    days: int | None  # answered with a number of days up to this (MIDAS); else one of the options
    options: list[Option]


class Questionnaire(Schema):
    key: str
    name: str
    title: str
    intro: str
    citation: str
    items: list[Item]


class Answered(Schema):
    text: str
    answer: str


class Result(Schema):
    key: str
    title: str
    maximum: int
    unit: str  # "" for points
    citation: str
    latest: Score | None
    change: str  # against the time before, in the product's words; "" without one
    bands: bool
    history: list[Score]
    answers: list[Answered]  # the answers of the last time
    help: str  # the line to help, as HTML of the server's own template; "" when it is not shown
    printed: str  # whose result it is, for the printed page


class Answers(Schema):
    answers: dict[str, str]  # {item key: the chosen value or the number of days, as text}


class Every(Schema):
    every: int | None  # days; None: no reminder


@router.get("", response=Questionnaires, operation_id="questionnaires_list")
def listing(request):
    from .views import overview

    return overview(request.user)


@router.get("/{key}", response=Questionnaire, operation_id="questionnaires_form")
def form(request, key: str):
    from . import views

    found = views.form(request.user, key)
    if found is None:
        raise HttpError(404, "no such questionnaire")
    return found


@router.post("/{key}", response=Outcome, operation_id="questionnaires_answer")
def answer(request, key: str, data: Answers):
    """A filled-in questionnaire: every question needs a valid answer."""
    from django.http import QueryDict

    from . import views

    post = QueryDict(mutable=True)
    for item, value in data.answers.items():
        post[f"item-{item}"] = value
    if views.answer(request, key, post) is None:
        raise HttpError(404, "no such questionnaire")
    return outcome(request)


@router.get("/{key}/result", response=Result, operation_id="questionnaires_result")
def result(request, key: str):
    from . import views

    found = views.outcome_of(request, key)
    if found is None:
        raise HttpError(404, "no such questionnaire")
    return found


@router.put("/{key}/reminder", response=Outcome, operation_id="questionnaires_reminder")
def reminder(request, key: str, data: Every):
    from . import views

    if not views.remind(request, key, str(data.every or "")):
        raise HttpError(404, "no such questionnaire")
    return outcome(request)
