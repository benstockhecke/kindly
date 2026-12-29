"""
The data sources for the app (ADR-0162; frontend/src/features/sources): the overview, one source, and the
questions asked before a source is connected, removed or its data deleted. The logic is the pages'
(sources.views); what kindly says about a source comes in the words of its templates, escaped there.

Connecting, disconnecting and deleting need a fresh sign-in, here as on the pages (core.reauth.fresh_for_api).
Uploading files stays a page of the server (sources/uploads.py encrypts the file while it arrives).
"""

from __future__ import annotations

from typing import Any, Literal

from ninja import Router, Schema
from ninja.errors import HttpError

from core.formdesc import FormState
from core.reauth import fresh_for_api
from core.said import Outcome, Said, outcome

router = Router(tags=["sources"])


class SourceCard(Schema):
    source: str
    name: str
    summary: str
    logo: str  # the address of its logo; "" without (then ``icon``)
    icon: str
    status: str  # "ok", "pending", "available", "failing", "paused", "attention"
    status_text: str
    href: str
    lines: list[str]  # last fetch and how many data types are on; or how it is connected
    switch: Literal["on", "off"] | None = None  # a source of files: switched on for "+ Enter" or not


class SourcesPage(Schema):
    connected: list[SourceCard]
    available: list[SourceCard]
    order: str  # where to say which source counts when several measure the same


@router.get("", response=SourcesPage, operation_id="sources_overview")
def overview(request):
    from . import views

    return views.overview_data(request)


class SourceAction(Schema):
    kind: str  # "link" (a page) or "sync" (fetch, check or compare now)
    label: str
    href: str
    main: bool


class TaskTarget(Schema):
    id: str
    name: str


class SettingChoice(Schema):
    value: str
    label: str
    parent: str  # the value of the field above it belongs to; "": always offered


class WriteSetting(Schema):
    """One setting for what kindly writes into the service (ADR-0170)."""

    key: str
    label: str
    kind: Literal["choice", "multi", "time", "text", "note", "check"]
    parent: str  # the field above (workspace above space ...); "": none
    help: str
    value: str | bool | list[str]
    choices: list[SettingChoice]


class SourceTasks(Schema):
    """Where kindly's tasks go in a task service (ADR-0091)."""

    intro: str  # HTML
    word: str  # what the service calls the place: "project", "list"
    choices: list[TaskTarget]
    chosen: str
    created: str  # HTML: the tasks kindly created; "" without


class DataTypeChoice(Schema):
    name: str
    label: str
    description: str
    on: bool
    mapped: bool  # kindly evaluates it; otherwise stored only
    needs: str  # "Needs: sleep."; "" without
    stored: str  # "120 records stored"; "" without
    delete: str  # where to delete what is stored, once it is switched off; "" otherwise


class SourcePage(Schema):
    source: str
    name: str
    summary: str
    logo: str
    icon: str
    status: str
    status_text: str
    connected: bool
    file_source: bool
    writes: bool  # writes into a calendar instead of fetching (ADR-0140)
    # in the server's words (HTML of sources/_detail.html); "" where there is nothing to say
    problems: str
    intro: str
    kept_data: str  # where to delete data kept from an earlier connection; "" without
    connection: str
    actions: list[SourceAction]
    written: str
    tasks: SourceTasks | None
    write_settings: list[WriteSetting]  # empty: nothing to set
    latest: str
    devices: str
    device_add: str
    counts: str
    states: str
    choices: list[DataTypeChoice]
    runs: str


@router.get("/{source}", response=SourcePage, operation_id="sources_source")
def source_page(request, source: str):
    from . import views

    return views.source_page(request, source)


class SwitchIn(Schema):
    on: bool


@router.put("/{source}/switch", response=Outcome, operation_id="sources_switch")
def switch(request, source: str, data: SwitchIn):
    """A source of files on or off for "+ Enter"; off keeps its data."""
    from . import views

    if not views.switch_file_source(request, source, data.on):
        raise HttpError(404, "no source of files")
    return outcome(request)


@router.post("/{source}/sync", response=Outcome, operation_id="sources_sync")
def sync(request, source: str):
    from . import views

    views.adapter_or_404(source)
    views.start_sync(request, source)
    return outcome(request)


class TargetIn(Schema):
    target: str


@router.put("/{source}/target", response=Outcome, operation_id="sources_task_target")
def task_target(request, source: str, data: TargetIn):
    from . import views

    views.set_task_target(request, source, data.target)
    return outcome(request)


class WriteSettingsIn(Schema):
    values: dict[str, str | bool | list[str]]


@router.put("/{source}/write-settings", response=Outcome, operation_id="sources_write_settings")
def write_settings(request, source: str, data: WriteSettingsIn):
    from . import views

    views.set_write_settings(request, source, data.values)
    return outcome(request)


class DataTypesIn(Schema):
    on: list[str]


@router.put("/{source}/data-types", response=Outcome, operation_id="sources_data_types")
def data_types(request, source: str, data: DataTypesIn):
    from . import views

    if not views.choose_data_types(request, source, data.on):
        raise HttpError(404, "not connected")
    return outcome(request)


class AskPage(Schema):
    """A question before something is connected, removed or deleted."""

    title: str
    intro: str  # HTML of sources/_ask_*.html: what happens, in the server's words
    form: FormState
    submit: str


class Asked(Schema):
    page: AskPage | None  # None: there is nothing to ask here (see ``next``)
    next: str  # where to go: after it is done, or because there is nothing to ask; "" while the form is open
    said: list[Said]


class AskIn(Schema):
    values: dict[str, Any]


def _ask(request, source: str, what: str, item: str, post) -> dict:
    from . import views

    if what not in views.ASK:
        raise HttpError(404, "no such question")
    fresh_for_api(request)
    page, target = views.ASK[what](request, source, post, item or None)
    return {"page": page, "next": target or "", "said": outcome(request)["said"]}


@router.get("/{source}/ask/{what}", response=Asked, operation_id="sources_ask")
def ask(request, source: str, what: str, item: str = ""):
    """``what``: "connect", "disconnect", "delete-data", "delete-type" (``item``: the data type), "device-add",
    "device-remove" (``item``: the device)."""
    return _ask(request, source, what, item, None)


@router.post("/{source}/ask/{what}", response=Asked, operation_id="sources_answer")
def answer(request, source: str, what: str, data: AskIn, item: str = ""):
    from core import formdesc

    return _ask(request, source, what, item, formdesc.post(data.values))
