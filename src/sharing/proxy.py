"""
Acting for someone else (ADR-0057). A person can allow a relative (a
personal account) to act for them: the share carries "proxy" (only the
sharing person sets it, guard trigger). The relative switches over on
"shared with me"; from then on, until they end it, every request runs as
the person: the in-memory pseudonym of the signed-in account is the
person's, so Row-Level Security and every page work as for the person.

What a proxy can never do: change the account (the user row refuses to be
saved, models.User.save), reach account, security, export, deletion,
sharing or data source pages, or act on as professional. Every switch is
in both security logs. The check runs on every request: an ended share ends
the acting at once.
"""

from __future__ import annotations

from django.shortcuts import redirect
from django.urls import Resolver404, resolve
from django.utils import timezone

SESSION = "acting_for"
# What a proxy may reach: the person's own area, without account, sharing and sources.
ALLOWED_NAMESPACES = frozenset(
    {
        "health",
        "analysis",
        "home",
        "mind",
        "contacts",
        "documents",
        "planner",
        "reminders",
        "meds",
        "questionnaires",
        "careplan",
        "visit",
        "women",
        "goals",
        "selfcare",
    }
)
ALLOWED_NAMES = frozenset(
    {"home", "folder", "proxy_end", "account_logout", "entry", "help", "people", "history", "themes", "profile_switch"}
)  # switching the role ends the acting (ADR-0154)


def allowed_name(name: str) -> bool:
    return name in ALLOWED_NAMES or (name or "").startswith("theme_")


def _share(user, share_id):
    from core.rls import subject_context

    from .models import ACCOUNT, Share

    with subject_context(user.subject_id):
        share = Share.objects.filter(pk=share_id, grantee_id=user.subject_id, kind=ACCOUNT).first()
    if share is None or not share.is_active(timezone.now()) or "proxy" not in (share.items or []):
        return None
    return share


class ProxyMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        share_id = request.session.get(SESSION) if user is not None and user.is_authenticated else None
        if share_id:
            # only a relative account acts for a person (ADR-0153)
            share = _share(user, share_id) if getattr(user, "is_relative", False) else None
            if share is None:
                request.session.pop(SESSION, None)
            else:
                try:
                    match = resolve(request.path_info)
                except Resolver404:
                    match = None
                if (
                    match is not None
                    and match.namespace not in ALLOWED_NAMESPACES
                    and not allowed_name(match.url_name)
                    and not request.path_info.startswith("/static/")
                ):
                    return redirect("home")  # account, sharing, sources: never as a proxy
                from .views import _people, shown_name

                person = _people([share.subject_id]).get(share.subject_id)
                user.real_subject_id = user.subject_id
                user.subject_id = share.subject_id
                user.acting_for = {"share": share.pk, "name": shown_name(person) if person else share.label}
                if person is not None:  # what the pages ask of the person: their settings, not the proxy's
                    for field in (
                        "womens_health",
                        "official_name",
                        "birth_year",
                        "body_formula",
                        "modules",
                        "modules_chosen",
                        "view_mode",
                        "account_type",
                    ):
                        setattr(user, field, getattr(person, field))  # in memory only: a proxy never saves the account
        return self.get_response(request)


def start(request, share) -> None:
    from accounts import audit

    from .views import _people

    request.session[SESSION] = share.pk
    person = _people([share.subject_id]).get(share.subject_id)
    audit.record(request, "proxy_started", detail="as proxy")
    if person is not None:
        audit.record(request, "proxy_started", user=person, actor=request.user, detail="by proxy")


def end(request):
    from accounts import audit

    acting = getattr(request.user, "acting_for", None)
    request.session.pop(SESSION, None)
    if acting:
        audit.record(request, "proxy_ended", detail="as proxy")
    return redirect("care:index")
