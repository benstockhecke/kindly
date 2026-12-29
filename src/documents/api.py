"""
The API of the documents (ADR-0162, ADR-0044): the list by kind, uploading (the file goes as a form), one
document with the values the worker read in a laboratory report, and taking those over. The logic is the pages'
(documents.views: listing, upload, detail_data, change, take, read_again). The file itself is served by the
server in a sandbox and never passes through the app.
"""

from __future__ import annotations

from datetime import date
from uuid import UUID

from django.http import QueryDict
from ninja import File, Form, Router, Schema
from ninja.errors import HttpError
from ninja.files import UploadedFile

from core.said import Outcome, Said, outcome

router = Router(tags=["documents"])


class DocRow(Schema):
    uid: str
    title: str
    dated: str  # the document's date, or the day of the blood sample a report names; "" without
    uploaded: str
    category: str
    sender: str
    values_found: bool


class DocCategory(Schema):
    key: str
    label: str
    count: int


class DocContact(Schema):
    id: int
    name: str


class DocsPage(Schema):
    documents: list[DocRow]
    categories: list[DocCategory]
    chosen: str
    contacts: list[DocContact]
    today: date


class DocUnit(Schema):
    key: str
    label: str


class EarlierValue(Schema):
    """A comparison value a report prints next to a value, against what kindly has for that day."""

    text: str
    state: str  # "new", "taken", "same", "differs"
    choosable: bool


class FoundValue(Schema):
    index: int
    name: str
    line: str  # the line of the report it was read from
    value: str
    unit: str
    units: list[DocUnit]
    unit_ok: bool
    low: str
    high: str
    taken: bool
    checked: bool
    earlier: list[EarlierValue]


class DocDetail(Schema):
    uid: str
    title: str
    meta: str
    image: bool  # a picture is shown on the page; a PDF is only downloaded
    file: str
    category: str
    issued_on: date | None
    contact: int | None
    note: str
    categories: list[DocCategory]
    contacts: list[DocContact]
    status: str  # of reading a laboratory report: "", "pending", "found", "taken", "none", "failed"
    scanned: bool  # read from a scan or photo, not from the text of a PDF
    skipped: str
    taken: str
    sampled: str
    found: list[FoundValue]


class DocIn(Schema):
    title: str = ""
    category: str = "other"
    issued_on: str = ""
    contact: str = ""
    note: str = ""


class DocSaved(Schema):
    saved: bool
    said: list[Said]
    uid: str | None


class TakeRow(Schema):
    index: int
    take: bool
    value: str = ""
    unit: str = ""
    low: str = ""
    high: str = ""
    earlier: list[bool] = []


class TakeIn(Schema):
    sampled_on: str
    rows: list[TakeRow]


def _mine(request, uid):
    from .models import Document

    document = Document.objects.filter(uid=uid, subject_id=request.user.subject_id).first()
    if document is None:
        raise HttpError(404, "not a document of your own")
    return document


@router.get("", response=DocsPage, operation_id="documents_list")
def listing(request, category: str = ""):
    from . import views

    return views.listing(request.user, category)


@router.post("", response=DocSaved, operation_id="documents_upload")
def upload(request, data: Form[DocIn], file: File[UploadedFile]):
    """A PDF, JPEG or PNG of at most 20 MB; stored encrypted. A laboratory report is then read by the worker."""
    from . import views

    post = QueryDict(mutable=True)
    post.update(data.dict())
    document = views.upload(request, post, file)
    return {**outcome(request), "uid": str(document.uid) if document else None}


@router.get("/{uid}", response=DocDetail, operation_id="documents_get")
def get(request, uid: UUID):
    from .views import detail_data

    return detail_data(request, _mine(request, uid))


@router.put("/{uid}", response=Outcome, operation_id="documents_change")
def change(request, uid: UUID, data: DocIn):
    from . import views

    post = QueryDict(mutable=True)
    post.update(data.dict())
    views.change(request, _mine(request, uid), post)
    return outcome(request)


@router.delete("/{uid}", response=Outcome, operation_id="documents_delete")
def delete(request, uid: UUID):
    from django.contrib import messages
    from django.utils.translation import gettext as _

    _mine(request, uid).delete()
    messages.success(request, _("The document has been deleted."))
    return outcome(request)


@router.post("/{uid}/read", response=Outcome, operation_id="documents_read")
def read(request, uid: UUID):
    from .views import read_again

    read_again(_mine(request, uid))
    return outcome(request)


@router.post("/{uid}/take", response=Outcome, operation_id="documents_take")
def take(request, uid: UUID, data: TakeIn):
    """Takes over, changes or removes the values of a report: a ticked row is stored as a laboratory value, a
    changed one replaces its value, one no longer ticked removes it."""
    from . import views

    post = QueryDict(mutable=True)
    post["sampled_on"] = data.sampled_on
    for row in data.rows:
        if row.take:
            post[f"take-{row.index}"] = "on"
        for key in ("value", "unit", "low", "high"):
            post[f"{key}-{row.index}"] = getattr(row, key)
        for n, wanted in enumerate(row.earlier):
            if wanted:
                post[f"prev-{row.index}-{n}"] = "on"
    views.take(request, _mine(request, uid), post)
    return outcome(request)
