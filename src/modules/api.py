"""
"Modules and packages" for the app (ADR-0162; frontend/src/features/modules). The logic is the page's
(modules.views: page_data, act). After a change the app loads the page again: menu and tabs follow the modules,
and what was said waits in the messages for that page.
"""

from __future__ import annotations

from typing import Any

from django.http import Http404
from ninja import Query, Router, Schema

router = Router(tags=["modules"])


class ModuleChip(Schema):
    key: str
    name: str
    on: bool
    sources: list[str]  # the person's sources that fill it


class PackageCard(Schema):
    key: str
    name: str
    icon: str
    for_whom: str
    description: str
    active: bool
    complete: bool  # all its building blocks are on
    question: str  # asked before it is switched off
    count_on: int
    count: int
    consent: bool  # switching it on needs the note about urges confirmed
    modules: list[ModuleChip]


class MissingModule(Schema):
    key: str
    name: str
    description: str
    icon: str
    consent: bool


class Recommended(Schema):
    uid: str
    key: str
    name: str
    description: str
    icon: str
    by: str
    consent: bool


class ConcernChoice(Schema):
    key: str
    label: str


class PackageGroup(Schema):
    name: str
    icon: str
    on: int
    open: bool
    packages: list[PackageCard]


class ModuleRow(Schema):
    key: str
    name: str
    icon: str
    description: str
    on: bool
    sources: list[str]
    advanced: bool  # for the detailed view
    packages: str  # the packages it is in


class ModuleArea(Schema):
    name: str
    icon: str
    on: int
    modules: list[ModuleRow]


class ModulesPage(Schema):
    tab: str  # "packages" or "modules"
    missing: MissingModule | None  # a module another page needs, switched off
    recommended: list[Recommended]  # packages a professional recommended
    sources: list[str]  # the person's data sources
    from_sources: list[ModuleChip]  # the modules they fill
    connect: str
    first_time: bool
    asked: bool  # the guided start was answered
    chosen: list[str]
    age: str
    concerns: list[ConcernChoice]
    ages: list[ConcernChoice]
    suggested: list[PackageCard]
    loose: list[PackageCard]
    groups: list[PackageGroup]
    areas: list[ModuleArea]
    highlight: str
    consent_needed: bool
    consent_text: str


def _person(request) -> None:
    if request.user.accompanies:
        raise Http404


@router.get("", response=ModulesPage, operation_id="modules_page")
def page(
    request,
    tab: str = "",
    package: str = "",
    missing: str = "",
    age: str = "",
    concern: list[str] = Query([]),  # noqa: B008 - ninja's way to read a repeated parameter
):
    from . import views

    _person(request)
    return views.page_data(request)


class ModulesAct(Schema):
    """What the page's forms sent: "action" ("package", "package_off", "save", "toggle", "on", "decline") and
    what belongs to it ("package", "module" (one or, for "save", several), "consent", "uid", "next")."""

    values: dict[str, Any]


class ModulesNext(Schema):
    next: str  # where the page is loaded again


@router.post("", response=ModulesNext, operation_id="modules_act")
def act(request, data: ModulesAct):
    from core import formdesc

    from . import views

    _person(request)
    return {"next": views.act(request, formdesc.post(data.values))}
