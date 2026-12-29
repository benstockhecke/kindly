"""
The API of the address book (ADR-0162, ADR-0043): the person's contacts, the directory of professionals with a
kindly account, and what the page can do. The logic is the page's (contacts.views: listing, directory, act).
"""

from __future__ import annotations

from typing import Literal

from ninja import Router, Schema
from ninja.errors import HttpError

from core.said import Outcome, outcome

router = Router(tags=["contacts"])


class Change(Schema):
    """A detail a linked professional changed since the person last looked."""

    field: Literal["name", "organisation", "phone", "email", "address"]
    before: str
    after: str


class ContactEntry(Schema):
    id: int
    name: str
    organisation: str
    phone: str
    email: str
    address: str
    profession: str  # of a linked professional; "" for an own contact
    role: str
    role_name: str
    note: str  # only for the person
    in_crisis_plan: bool
    linked: bool  # linked with a professional's account: they keep their details up to date themselves
    gone: bool  # the linked account is no longer available; what was last seen stays
    changes: list[Change]


class RoleChoice(Schema):
    key: str
    label: str


class AddressBook(Schema):
    professional: list[ContactEntry]
    private: list[ContactEntry]
    roles: list[RoleChoice]
    min_query: int  # the directory answers from this many letters on


class DirectoryEntry(Schema):
    token: str  # links the contact; valid for an hour
    name: str
    profession: str = ""
    organisation: str = ""
    address: str = ""


class Directory(Schema):
    results: list[DirectoryEntry]
    limited: bool  # searched very often: wait a little, or enter the contact by hand


class ContactIn(Schema):
    professional: str = ""  # a token of the directory; then the details come from the professional
    name: str = ""
    organisation: str = ""
    phone: str = ""
    email: str = ""
    address: str = ""
    role: str = "other"
    note: str = ""
    in_crisis_plan: bool = False


def _act(request, action: str, pk: int | None = None, data: ContactIn | None = None):
    from django.http import QueryDict

    from .views import act

    post = QueryDict(mutable=True)
    post["action"] = action
    if pk is not None:
        post["id"] = str(pk)
    if data is not None:
        for key, value in data.dict().items():
            if key == "in_crisis_plan":
                post[key] = "on" if value else ""
            else:
                post[key] = value
    if not act(request, post):
        raise HttpError(404, "not a contact of your own")
    return outcome(request)


@router.get("", response=AddressBook, operation_id="contacts_list")
def listing(request):
    from .views import listing as found

    return found(request.user.subject_id)


@router.get("/directory", response=Directory, operation_id="contacts_directory")
def directory(request, q: str = ""):
    """Professionals with a kindly account, by name, practice or place; limited per person and day."""
    from .views import directory as search

    results, limited = search(request.user, q)
    return {"results": results, "limited": limited}


@router.post("", response=Outcome, operation_id="contacts_add")
def add(request, data: ContactIn):
    return _act(request, "add", data=data)


@router.put("/{pk}", response=Outcome, operation_id="contacts_edit")
def edit(request, pk: int, data: ContactIn):
    """Role, note and the crisis plan; the details only of an own contact (a linked one's come from the account)."""
    return _act(request, "edit", pk, data)


@router.post("/{pk}/{action}", response=Outcome, operation_id="contacts_change")
def change(request, pk: int, action: Literal["seen", "unlink", "delete"]):
    """ "seen": the changed details are noted; "unlink": the details stay as an own entry; "delete"."""
    return _act(request, action, pk)
