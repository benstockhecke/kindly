"""
The navigation of the administration (ADR-0152): one register for the menu, the marking of the current page, the
breadcrumbs, the page titles and the counts in the menu.

Seven areas cut by task, in line with the roles of ADR-0150, so that most roles see one or two areas:

    Übersicht
    Konten          Konten · Einladungen · Fachkonten · Gruppen
    Angebot         Bausteine und Themen · Medizinische Funktionen · Katalog · Wissen
    Betrieb         System · Datenquellen · Wartung und Ankündigungen · Mails
    Sicherheit und Datenschutz   Sicherheitseinstellungen · Protokolle · Datenschutz
    Rückmeldungen und Nutzung    Rückmeldungen · Nutzung
    Eigentümer      Rollen · Technische Verwaltung

Every page of the namespace "administration" belongs to exactly one entry, as its own page or as one of its
pages (tests/test_admin_nav.py): a new page without an entry fails the test, so the menu does not grow again
without a plan. An entry is shown when the account may open its page; the rights are the same as the views
check (core.administration), this only decides what is shown.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from django.urls import reverse
from django.utils.translation import gettext_lazy as _


def anyone(user) -> bool:
    return True


def owner(user) -> bool:
    return user.is_superuser


def may(*codes: str) -> Callable:
    """Any one of these rights."""
    return lambda user: any(user.has_perm(code) for code in codes)


def _in_beta(rule: Callable) -> Callable:
    """Only while the beta runs (KINDLY_BETA): without it nobody can send a report, so the entry would be empty."""

    def allowed(user) -> bool:
        from django.conf import settings

        return settings.KINDLY_BETA and rule(user)

    return allowed


@dataclass(frozen=True)
class Entry:
    key: str
    label: object  # menu = page heading = <title>
    url: str  # url name in the namespace "administration"; with a colon a full name (Django's admin)
    pages: tuple = ()  # url names of the pages below it
    allowed: Callable = anyone
    subtitle: object = ""  # a line under the heading that says what the page is about


@dataclass(frozen=True)
class Area:
    key: str
    label: object  # empty: no heading (the overview)
    entries: tuple


AREAS = (
    Area("start", "", (Entry("overview", _("Overview"), "index"),)),
    Area(
        "accounts",
        _("Accounts"),
        (
            Entry(
                "users",
                _("Accounts"),
                "users",
                ("user", "user_action", "user_roles", "user_invitation_link", "account_note"),
                may("accounts.view_user"),
            ),
            Entry(
                "invitations",
                _("Invitations"),
                "invitations",
                ("invite", "invitation_new", "invitation", "invitation_revoke", "invitation_link"),
                may("accounts.invite_user"),
            ),
            Entry(
                "professionals",
                _("Professional accounts"),
                "professionals",
                ("professional_decide",),
                may("accounts.review_professional"),
            ),
            Entry(
                "groups", _("Groups"), "groups", ("group_new", "group", "group_parts"), may("accounts.view_persongroup")
            ),
        ),
    ),
    Area(
        "offer",
        _("Offer"),
        (
            Entry(
                "blocks",
                _("Building blocks and themes"),
                "blocks",
                ("block", "block_audience", "block_action", "block_request", "block_policy"),
                may("modules.view_cataloguepolicy"),
            ),
            Entry("medical", _("Medical functions"), "medical", ("medical_change",), may("core.view_medicalpart")),
            Entry(
                "catalog",
                _("Catalogue"),
                "catalog",
                ("catalog_new", "catalog_edit"),
                may("health.view_concept"),
                subtitle=_("The quantities every source is translated into"),
            ),
            Entry(
                "knowledge",
                _("Knowledge"),
                "knowledge",
                (),
                may("assistant.view_knowledge"),
                subtitle=_("What the assistant learnt from studies and guidelines"),
            ),
        ),
    ),
    Area(
        "operation",
        _("Operation"),
        (
            Entry("system", _("System"), "system", ("deadline_new", "deadline_save")),
            Entry("sources", _("Data sources"), "sources", ("source_pause", "schedule"), may("sources.view_schedule")),
            Entry("service_keys", _("Access to services"), "service_keys", (), may("sources.view_servicekey")),
            Entry(
                "operations",
                _("Maintenance and announcements"),
                "operations",
                ("maintenance_change", "announcement_new", "announcement", "announcement_action"),
                may("notices.view_announcement"),
            ),
            Entry("mails", _("Mails"), "mails", ("test_mail",), may("accounts.preview_mail")),
        ),
    ),
    Area(
        "security",
        _("Security and privacy"),
        (
            Entry("security", _("Security settings"), "security", (), may("accounts.view_securitypolicy")),
            Entry(
                "logs",
                _("Logs"),
                "logs",
                ("security_log", "audit_log", "operations_log"),
                may("accounts.view_securityevent", "accounts.view_auditevent", "core.view_opsevent"),
            ),
            Entry(
                "privacy",
                _("Privacy"),
                "privacy",
                ("data_request_new", "data_request", "breach_new", "breach"),
                may("accounts.view_datarequest", "accounts.view_breach"),
            ),
        ),
    ),
    Area(
        "reports",
        _("Reports and use"),
        (
            Entry(
                "feedback",
                _("Reports"),
                "feedback",
                ("feedback_detail", "feedback_snapshot"),
                _in_beta(may("feedback.view_feedback")),
                subtitle=_("What people noticed in the beta, in their own words"),
            ),
            Entry("usage", _("Use"), "usage", (), may("core.view_usagecount"), subtitle=_("How the site is used")),
        ),
    ),
    Area(
        "owners",
        _("Owners"),
        (
            Entry("roles", _("Roles"), "roles", ("role_new", "role_edit", "role_delete"), owner),
            Entry(
                "technical",
                _("Technical administration"),
                "admin:index",
                (),
                owner,
                subtitle=_("Django's admin, for unusual cases"),
            ),
        ),
    ),
)

ENTRIES = {e.key: e for area in AREAS for e in area.entries}
AREA_OF = {e.key: area for area in AREAS for e in area.entries}
# url name -> the entry it belongs to
OWNER = {name: e for e in ENTRIES.values() for name in (e.url, *e.pages) if ":" not in name}


def entry_for(url_name: str | None) -> Entry | None:
    return OWNER.get(url_name or "")


def url_of(entry: Entry) -> str:
    return reverse(entry.url if ":" in entry.url else f"administration:{entry.url}")


def visible(user) -> list[tuple[Area, list[Entry]]]:
    """The areas with the entries this account may open, empty areas left out."""
    found = []
    for area in AREAS:
        entries = [e for e in area.entries if e.allowed(user)]
        if entries:
            found.append((area, entries))
    return found


# Up to this many entries, phones show them as one row instead of behind "Menu" (E2).
ROW_AT_MOST = 5


def context(request) -> dict:
    """The menu of the administration for base.html; only for administration accounts."""
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated or not (user.is_staff or user.is_superuser):
        return {}
    if getattr(request, "kindly_mfa_pending", False) or getattr(request, "kindly_consent_pending", False):
        return {}
    match = getattr(request, "resolver_match", None)
    here = entry_for(match.url_name) if match is not None and match.namespace == "administration" else None
    from . import attention

    counts = attention.counts(request)
    areas, total = [], 0
    for area, entries in visible(user):
        rows = [
            {
                "key": e.key,
                "label": e.label,
                "url": url_of(e),
                "current": here is not None and e.key == here.key,
                "count": counts.get(e.key, 0),
                "external": ":" in e.url,
            }
            for e in entries
        ]
        total += len(rows)
        # an area with only one entry the account may open shows no heading, only the entry (E1)
        areas.append({"key": area.key, "label": area.label if len(rows) > 1 else "", "entries": rows})
    crumbs = []
    if here is not None and match.url_name != here.url:
        area = AREA_OF[here.key]
        if area.label and area.label != here.label:
            crumbs.append({"label": area.label, "url": ""})
        crumbs.append({"label": here.label, "url": url_of(here) if here.allowed(user) else ""})
    return {
        "admin_nav": {
            "areas": areas,
            "here": here,
            "crumbs": crumbs,
            "row": total <= ROW_AT_MOST,
            "first_level": here is not None and match.url_name == here.url,
        }
    }
