"""
The API of the report for an appointment and the emergency card (ADR-0162, ADR-0052). The logic is the pages'
(visit.views: report_data, save_questions, card_data, save_card). The report itself comes as a finished
document, HTML of the server's templates: the same ones print it and show it to those it is shared with, so
the app shows it and never builds it.
"""

from __future__ import annotations

from django.http import QueryDict
from ninja import Router, Schema
from ninja.errors import HttpError

from core.said import Outcome, outcome

router = Router(tags=["visit"])


class ReportKind(Schema):
    """A version of the report for a field (general, sleep laboratory, gynaecology ...)."""

    key: str
    title: str
    for_whom: str


class SuggestedQuestion(Schema):
    key: str
    text: str


class VisitReport(Schema):
    kind: ReportKind
    kinds: list[ReportKind]
    days: int
    periods: list[int]
    questions: str
    suggestions: list[SuggestedQuestion]  # questions many ask, not yet among the person's
    document: str  # the report, HTML of the server's own templates


class QuestionsIn(Schema):
    questions: str


class CardContact(Schema):
    id: int
    name: str
    phone: str
    chosen: bool


class EmergencyCardOut(Schema):
    has_card: bool
    blood_group: str
    allergies: str
    conditions: str
    implants: str
    donor: str
    other: str
    who: str  # name and year of birth, as printed
    medications: str  # from the medication plan, as the card prints them
    supplements: str
    blood_groups: list[str]
    contacts: list[CardContact]
    source: str  # "from kindly, as of 11.12.2026"


class EmergencyCardIn(Schema):
    blood_group: str = ""
    allergies: str = ""
    conditions: str = ""
    implants: str = ""
    donor: str = ""
    other: str = ""
    contacts: list[int] = []  # up to five of the address book


@router.get("/report", response=VisitReport, operation_id="visit_report")
def report(request, kind: str = "", days: str = ""):
    from .views import report_data

    return report_data(request, kind, days)


@router.put("/report/questions", response=Outcome, operation_id="visit_questions")
def questions(request, data: QuestionsIn):
    from .views import save_questions

    save_questions(request, data.questions)
    return outcome(request)


@router.post("/report/questions/{key}", response=Outcome, operation_id="visit_question_take")
def take_question(request, key: str):
    """Takes a suggested question over into the person's own."""
    from . import report as R
    from .views import save_questions

    if key not in R.MENOPAUSE_QUESTIONS:
        raise HttpError(404, "no such question")
    save_questions(request, add=key)
    return outcome(request)


@router.get("/emergency", response=EmergencyCardOut, operation_id="visit_card")
def card(request):
    from .views import card_data

    return card_data(request.user)


@router.put("/emergency", response=Outcome, operation_id="visit_card_save")
def save(request, data: EmergencyCardIn):
    from .views import save_card

    post = QueryDict(mutable=True)
    post.update({k: v for k, v in data.dict().items() if k != "contacts"})
    post.setlist("contact", [str(pk) for pk in data.contacts])
    save_card(request, post)
    return outcome(request)
