"""
The API of medications and supplements (ADR-0162, ADR-0049, ADR-0063): the plan of today, the current ones with
how the intake went, the form's data with what kindly read on a package (ADR-0064/0065), and what the page can
do. The logic is the page's (meds.views: page, editing, save_med, put_photo, act). kindly gives no medical
advice; what a card says about intake and side effects are the product's words.
"""

from __future__ import annotations

from datetime import date
from typing import Literal
from uuid import UUID

from django.http import QueryDict
from ninja import File, Router, Schema
from ninja.errors import HttpError
from ninja.files import UploadedFile

from core.said import Outcome, Said, outcome

router = Router(tags=["meds"])


class Intake(Schema):
    """One planned intake of today."""

    uid: str
    slot: str  # "08:00"
    label: str
    dose: str
    state: Literal["open", "taken", "skipped"]
    assumed: bool = False  # "taken" entered by kindly: the person only says when it was forgotten (2026-12-15)
    assume_taken: bool = False  # the medication counts as taken unless the person says otherwise


class MedCard(Schema):
    uid: str
    label: str
    form: str
    active: str
    line: str  # "1 tablet · 08:00, 20:00 · for blood pressure"
    note: str
    as_needed: bool
    unreminded: bool  # fixed times without a reminder: ticked off in the plan
    assume_taken: bool = False  # taken unless the person says otherwise (request, 2026-12-15
    photo: str  # the address of the package's photo; "" without
    intake: str  # how many planned intakes of the last 14 days were marked as taken
    needed: str  # how often it was taken in the last 30 days (when needed)
    effects: list[str]


class MedEnded(Schema):
    uid: str
    label: str
    until: str


class MedChoice(Schema):
    key: str
    label: str


class DayPlan(Schema):
    day: date
    plan: list[Intake]  # all still "open": it is a day to come


class AsNeeded(Schema):
    uid: str
    label: str


class TakenAsNeeded(Schema):
    id: str  # the entry, to remove it
    uid: str
    label: str
    time: str  # "" when entered afterwards for that day


class MedsPage(Schema):
    supplement_page: bool
    today: date
    day: date  # the day whose plan is shown: today, or one of the last 30 days (request, 2026-12-14
    first_day: date  # the earliest that can be chosen
    plan: list[Intake]
    as_needed: list[AsNeeded]  # taken when needed: can be noted for the day shown
    taken_as_needed: list[TakenAsNeeded]  # noted on the day shown
    ahead: list[DayPlan]  # the next 7 days, for offline use (ADR-0163)
    current: list[MedCard]
    ended: list[MedEnded]
    kinds: list[MedChoice]
    forms: list[MedChoice]
    strengths: list[str]  # of a side effect, from "hardly" (0) to "strong" (3)
    lookup_offered: bool


class LookupSource(Schema):
    url: str
    title: str


class MedLookup(Schema):
    status: str  # "pending", "found", "none", "unavailable", "failed"
    active: str
    strength: str
    sources: list[LookupSource]


class MedEditing(Schema):
    uid: str
    name: str
    active: str
    strength: str
    dose: str
    reason: str
    note: str
    form: str
    times: list[str]
    as_needed: bool
    kind: str
    remind: bool
    assume_taken: bool
    photo: str
    start: date | None
    end: date | None
    by_email: bool
    reading: str  # of the package's photo: "pending", "done", "failed" or ""
    lines: list[str]  # read on the package: one of them is the product's name
    lookup: MedLookup | None
    lookup_offered: bool
    lookup_query: str  # all that is sent to the search engine


class MedIn(Schema):
    name: str = ""
    active: str = ""
    strength: str = ""
    dose: str = ""
    reason: str = ""
    note: str = ""
    form: str = "other"
    times: list[str] = []
    as_needed: bool = False
    start: str = ""
    end: str = ""
    by_email: bool = False
    kind: str = "medication"
    remind: bool = False
    assume_taken: bool = False  # taken unless the person says otherwise (request, 2026-12-15


class MedSaved(Schema):
    saved: bool
    said: list[Said]
    uid: str | None  # of the medication saved, for its photo


class MedActionIn(Schema):
    slot: str = ""  # taken, skipped
    day: str = ""
    strength: str = "1"  # effect
    text: str = ""
    line: str = ""  # take_line
    entry: str = ""  # remove_needed: the intake when needed to remove


def _fields(data: MedIn, **more) -> QueryDict:
    post = QueryDict(mutable=True)
    for key, value in data.dict().items():
        if key == "times":
            post.setlist("time", value)
        elif isinstance(value, bool):
            post[key] = "on" if value else ""
        else:
            post[key] = value
    post.update(more)
    return post


def _save(request, post) -> dict:
    from django.contrib import messages
    from django.utils.translation import gettext as _

    from .views import save_med

    known, med = save_med(request, post)
    if not known:
        raise HttpError(404, "not a medication of your own")
    if med is not None:
        messages.success(request, _("Saved."))
    return {**outcome(request), "uid": str(med.uid) if med else None}


def _mine(request, uid):
    from .views import _med

    med = _med(request.user.subject_id, uid)
    if med is None:
        raise HttpError(404, "not a medication of your own")
    return med


@router.get("", response=MedsPage, operation_id="meds_list")
def listing(request, only: Literal["medication", "supplement"] = "medication", day: str = ""):
    from .views import page

    return page(request.user, only, day)


class BarcodeIn(Schema):
    code: str  # what the camera read: the PZN as Code 39, or the Data Matrix of the package


class Product(Schema):
    """A product by the barcode's PZN or a photo of the package's front (ADR-0174): the worker looks it up; the
    page asks until it is done and fills its form."""

    uid: str | None  # None: nothing to look up (no PZN read, or a picture kindly cannot open)
    status: str  # "pending", "found", "none", "unavailable", "failed", "refused"
    pzn: str
    name: str
    strength: str
    form: str
    active: str
    lines: list[str]  # read on the photo, the largest print first: the name can be chosen among them
    sources: list[LookupSource]


@router.post("/barcode", response=Product, operation_id="meds_barcode")
def barcode(request, data: BarcodeIn):
    from .views import look_up_barcode

    return look_up_barcode(request.user.subject_id, data.code)


@router.post("/package", response=Product, operation_id="meds_package")
def package(request, photo: File[UploadedFile]):
    """A photo of the package's front (JPEG or PNG, at most 20 MB), read on kindly's server."""
    from .views import look_up_package

    return look_up_package(request.user.subject_id, photo)


@router.get("/product/{uid}", response=Product, operation_id="meds_product")
def product(request, uid: UUID):
    from .views import product_found

    found = product_found(request.user.subject_id, uid)
    if found is None:
        raise HttpError(404, "no such lookup")
    return found


@router.post("", response=MedSaved, operation_id="meds_add")
def add(request, data: MedIn):
    return _save(request, _fields(data, action="add"))


@router.get("/{uid}", response=MedEditing, operation_id="meds_get")
def get(request, uid: UUID):
    from .views import editing

    found = editing(request.user, uid)
    if found is None:
        raise HttpError(404, "not a medication of your own")
    return found


@router.put("/{uid}", response=MedSaved, operation_id="meds_edit")
def edit(request, uid: UUID, data: MedIn):
    return _save(request, _fields(data, action="edit", uid=str(uid)))


@router.post("/{uid}/photo", response=Outcome, operation_id="meds_photo")
def photo(request, uid: UUID, photo: File[UploadedFile]):
    """The photo of the package (JPEG or PNG, at most 20 MB): place and time are removed, kindly reads it."""
    from .views import put_photo

    put_photo(request, _mine(request, uid), photo)
    return outcome(request)


@router.delete("/{uid}/photo", response=Outcome, operation_id="meds_photo_remove")
def drop_photo(request, uid: UUID):
    from .models import MedicationPhoto

    MedicationPhoto.objects.filter(medication=_mine(request, uid)).delete()
    return outcome(request)


Action = Literal[
    "taken",
    "skipped",
    "open",
    "needed",
    "remove_needed",
    "effect",
    "stop",
    "resume",
    "delete",
    "take_line",
    "lookup",
    "take_lookup",
]


@router.post("/{uid}/{action}", response=Outcome, operation_id="meds_act")
def change(request, uid: UUID, action: Action, data: MedActionIn):
    from .views import act

    post = QueryDict(mutable=True)
    post.update({"action": action, "uid": str(uid), **data.dict()})
    if not act(request, post):
        raise HttpError(404, "not a medication of your own")
    return outcome(request)
