"""
The API of sharing (ADR-0162; frontend/src/features/sharing): the person's shares (create, change, end), requests
for a focus, and notes for the next session. The logic is the pages' (sharing.views); the forms stay Django forms,
described for the app (core/formdesc.py).

Everything that changes who sees what needs a fresh sign-in, here as on the pages (core.reauth.fresh_for_api):
a stale one is answered with 401, and the app loads its page again, which asks for the password.
"""

from __future__ import annotations

from typing import Any

from ninja import Router, Schema
from ninja.errors import HttpError

from core.formdesc import FormState
from core.reauth import fresh_for_api
from core.said import Outcome, Said, outcome

router = Router(tags=["sharing"])


class NoteIn(Schema):
    share: int  # one of the person's own active shares with an account
    text: str


@router.post("/notes", response=Outcome, operation_id="sharing_note")
def note(request, data: NoteIn):
    """A note for the next session: the chosen person sees it with the shared data. No chat."""
    from .views import leave_note

    leave_note(request, data.share, data.text[:2000])
    return outcome(request)


@router.delete("/notes/{pk}", response=Outcome, operation_id="sharing_note_delete")
def note_delete(request, pk: int):
    from .views import drop_note

    if not drop_note(request, pk):
        raise HttpError(404, "not a note of your own")
    return outcome(request)


class ShareArea(Schema):
    short: str
    long: str
    limited: bool  # only chosen values of the area


class ShareCard(Schema):
    id: int
    label: str
    role: str
    kind: str  # "account" or "link"
    state: str  # "active", "locked" (after wrong codes), "ended"
    who: str  # the account's name; "" while the person has not signed in (or for a link)
    who_note: str  # profession and practice: the person's own statement, not checked
    areas: list[ShareArea]
    paused: list[str]  # areas paused because their module is switched off
    sees: str
    may: str
    team: list[str]  # colleagues of the practice the person does not share with yet
    until: str
    focus: str  # "3 agreed values"; "" without
    last_looked: str
    asked: bool  # a request for a focus waits


class FocusAsked(Schema):
    id: int
    name: str


class SharesPage(Schema):
    active: list[ShareCard]
    ended: list[ShareCard]
    asked: list[FocusAsked]
    received: str  # "2 people share with you"; "" when nobody does
    care: str
    may_label: str


@router.get("", response=SharesPage, operation_id="sharing_overview")
def overview(request):
    from . import views

    return views.shares_overview(request)


@router.post("/{pk}/end", response=Outcome, operation_id="sharing_end")
def end(request, pk: int):
    from . import views

    fresh_for_api(request)
    if not views.end_share(request, pk):
        raise HttpError(404, "not an open share of yours")
    return outcome(request)


@router.post("/{pk}/team", response=Outcome, operation_id="sharing_team")
def team(request, pk: int):
    from . import views

    fresh_for_api(request)
    views.share_with_team(request, pk)
    return outcome(request)


class Relation(Schema):
    key: str
    name: str
    group: str  # "medical", "counselling", "relative", "private"


@router.get("/relations", response=list[Relation], operation_id="sharing_relations")
def relations(request):
    from . import views

    return views.relations()


class ScopeValue(Schema):
    code: str
    name: str
    checked: bool


class ScopeArea(Schema):
    """The finer choice: an area limited to single values (sent back as ``limit_<key>`` and ``value_<key>``)."""

    key: str
    label: str
    limited: bool
    values: list[ScopeValue]


class NewShare(Schema):
    role: str
    role_name: str
    form: FormState
    scope: list[ScopeArea]
    usual: list[str]  # the areas often chosen for the relation
    usual_on: bool  # they are ticked
    linked: str  # the contact whose account the share goes to straight; "" otherwise


def _role(request, role: str, usual: bool) -> str:
    """The relation asked for; and the query as the pages' functions read it ("usual" only when it is on)."""
    from .domains import ROLES

    if role not in ROLES:
        raise HttpError(404, "no such relation")
    if not usual and "usual" in request.GET:
        request.GET = request.GET.copy()
        del request.GET["usual"]
    return role


@router.get("/new", response=NewShare, operation_id="sharing_new")
def new(request, role: str, usual: bool = False, contact: str = ""):
    """The form of a new share for a relation. ``usual``: tick what is usual for it; ``contact``: a contact of
    the address book to share with."""
    from . import views

    fresh_for_api(request)
    return views.new_share_page(request, _role(request, role, usual))


class FormIn(Schema):
    values: dict[str, Any]  # {name: text | [texts] | true/false}, as core/formdesc.py describes the fields


class Created(Schema):
    made: str  # "account", "link" (its address and code are shown once: GET /sharing/link) or "" (see ``form``)
    page: NewShare
    said: list[Said]


@router.post("/new", response=Created, operation_id="sharing_create")
def create(request, data: FormIn, role: str, usual: bool = False, contact: str = ""):
    from core import formdesc

    from . import views

    fresh_for_api(request)
    post = formdesc.post(data.values)
    made, form = views.create_share(request, _role(request, role, usual), post)
    return {"made": made, "page": views.new_share_page(request, role, form, post), "said": outcome(request)["said"]}


class NewLink(Schema):
    url: str
    code: str
    until: str


@router.get("/link", response=NewLink, operation_id="sharing_link")
def link(request):
    """The link and the access code just made. Handed out once: a second call finds nothing."""
    from . import views

    found = views.created_link(request)
    if found is None:
        raise HttpError(404, "no new link to show")
    return found


class FocusRow(Schema):
    name: str
    reason: str


class EditShare(Schema):
    id: int
    label: str
    account: bool  # documents and permissions only with an account, never by link
    form: FormState
    scope: list[ScopeArea]
    focus: list[FocusRow]  # the agreed focus, which can be taken back


@router.get("/{pk}/edit", response=EditShare, operation_id="sharing_edit")
def edit(request, pk: int):
    from . import views

    fresh_for_api(request)
    return views.edit_page(request, pk)


@router.delete("/{pk}/focus", response=Outcome, operation_id="sharing_focus_reset")
def focus_reset(request, pk: int):
    from . import views

    fresh_for_api(request)
    views.reset_focus(request, pk)
    return outcome(request)


class AskedValue(Schema):
    code: str
    name: str
    reason: str
    area: str
    opens: bool  # its area is not shared yet: not ticked in advance, and then only this value
    adds: bool  # added to the chosen values of a limited area


class FocusRequest(Schema):
    name: str
    who_note: str
    opens: list[str]  # the areas the request would open
    rows: list[AskedValue]


@router.get("/{pk}/request", response=FocusRequest, operation_id="sharing_request")
def focus_request(request, pk: int):
    from . import views

    fresh_for_api(request)
    found = views.request_page(request, pk)
    if found is None:
        raise HttpError(404, "no open request for this share")
    return found


class DecisionIn(Schema):
    approve: bool
    keep: list[str] = []
    only: list[str] = []  # of the kept values that open an area: share only the value, not the area


@router.post("/{pk}/request", response=Outcome, operation_id="sharing_decide")
def decide(request, pk: int, data: DecisionIn):
    from . import views

    fresh_for_api(request)
    done = views.decide(request, pk, data.approve, data.keep, data.only)
    found = outcome(request)
    return {"saved": done, "said": found["said"]}


class Talk(Schema):
    id: int  # the share the conversation runs along
    name: str
    initials: str
    unread: int
    last: str  # "12.12.2026 09:30 · the beginning of the last message"; "" without one
    state: str  # "open", "off" (messages switched off), "ended" (the sharing ended: read only)


class Talks(Schema):
    talks: list[Talk]
    help: str  # HTML of sharing/_not_urgent.html: not for emergencies, where help is day and night


@router.get("/messages", response=Talks, operation_id="sharing_messages")
def talks(request):
    from . import message_views

    return message_views.person_talks(request)


class TalkLine(Schema):
    id: int
    mine: bool
    at: str
    text: str
    read: bool  # an own message the other side has read


class TalkPage(Schema):
    id: int
    name: str
    who_note: str
    items: list[TalkLine]
    state: str
    most: int  # the longest message, in characters
    help: str


@router.get("/messages/{pk}", response=TalkPage, operation_id="sharing_talk")
def talk(request, pk: int):
    """One conversation. Reading it marks the other side's messages as read."""
    from . import message_views

    return message_views.person_talk(request, pk)


class MessageIn(Schema):
    text: str


@router.post("/messages/{pk}", response=Outcome, operation_id="sharing_message_send")
def message_send(request, pk: int, data: MessageIn):
    from . import message_views

    sent = message_views.person_send(request, pk, data.text)
    return {"saved": sent, "said": outcome(request)["said"]}


class MessagesSwitch(Schema):
    off: bool


@router.put("/messages/{pk}/switch", response=Outcome, operation_id="sharing_messages_switch")
def messages_switch(request, pk: int, data: MessagesSwitch):
    from . import message_views

    message_views.person_switch_messages(request, pk, data.off)
    return outcome(request)


# last: "/{pk}" would otherwise answer for the fixed paths above ("/messages", "/link", ...)
class Changed(Schema):
    saved: bool
    page: EditShare
    said: list[Said]


@router.put("/{pk}", response=Changed, operation_id="sharing_change")
def change(request, pk: int, data: FormIn):
    from core import formdesc

    from . import views

    fresh_for_api(request)
    post = formdesc.post(data.values)
    stored, form = views.change_share(request, pk, post)
    return {"saved": stored, "page": views.edit_page(request, pk, form, post), "said": outcome(request)["said"]}
