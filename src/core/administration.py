"""
What every page of the administration needs (ADR-0098): the access check and
Django's change history. In core, so that apps with administration pages of
their own (feedback) do not depend on accounts.
"""

from __future__ import annotations

from functools import wraps

from django.contrib.admin.models import LogEntry
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied

from .contributions import Provider


def administration(permission: str | None = None):
    """Administration accounts only, and optionally one Django permission."""

    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            user = request.user
            if not user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if not (user.is_staff or user.is_superuser) or not user.is_active:
                raise PermissionDenied
            if permission and not user.has_perm(permission):
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return wrapper

    return decorator


def history(request, obj, flag, message: str) -> None:
    """Django's change history."""
    LogEntry.objects.log_actions(
        request.user.pk, type(obj).objects.filter(pk=obj.pk), flag, change_message=message, single_object=True
    )


# The audit log (ADR-0148) lives in accounts; apps below it note what the administration looked at through this.
viewed = Provider(
    "note in the audit log that an administration account looked at something",
    default=lambda request, target, detail="": None,
)


# --- Lists (ADR-0152, AP4): paging and the filter bar ----------------------------------------------------------

PER_PAGE = 50


def paginate(request, items, per_page: int = PER_PAGE) -> dict:
    """{"page_obj", "page_query"} for administration/_page/pager.html: 50 a page; the filters stay in the address."""
    from django.core.paginator import Paginator

    page_obj = Paginator(items, per_page).get_page(request.GET.get("page"))
    query = request.GET.copy()
    query.pop("page", None)
    encoded = query.urlencode()
    return {"page_obj": page_obj, "page_query": f"{encoded}&" if encoded else ""}


def tabs(request, param: str, options, current: str) -> list[tuple]:
    """The tabs of a filter bar: (url, label, count or None, current) for administration/_page/tabs.html. Other
    filters stay, the page starts again at 1. options: (value, label, count or None)."""
    found = []
    for value, label, count in options:
        query = request.GET.copy()
        query.pop("page", None)
        if value:
            query[param] = value
        else:
            query.pop(param, None)
        encoded = query.urlencode()
        found.append((f"?{encoded}" if encoded else "?", label, count, value == current))
    return found


# --- Colours of states (ADR-0152, AP5) -------------------------------------------------------------------------
# Red only for "you have to act"; ochre for "soon"; the accent for "fine / on"; neutral for every other state.
# Templates: <span class="badge {{ "account:"|add:u.status|badge }}"> (core/templatetags/admin_ui.py).
LEVEL_CLASS = {"now": "badge--warn", "soon": "badge--soon", "ok": "badge--ok", "neutral": ""}
STATE_LEVELS = {
    "account:active": "ok",
    "account:unconfirmed": "neutral",
    "account:invited": "neutral",
    "account:locked": "neutral",
    "account:deletion": "neutral",
    "admin:no_factor": "now",  # an administration account without a second factor
    "report:new": "neutral",
    "report:open": "neutral",
    "professional:pending": "soon",
    "identity:unchecked": "soon",
    "link:active": "ok",
    "link:used_up": "neutral",
    "link:expired": "neutral",
    "link:revoked": "neutral",
    "source:paused": "soon",
    "maintenance:on": "now",
    "maintenance:off": "neutral",
    "event:login_failed": "soon",
    "event:mfa_failed": "soon",
    "right:sensitive": "soon",
    "request:overdue": "now",
    "request:soon": "soon",
    "breach:unreported": "now",
    "deadline:over": "now",
    "deadline:week": "now",
    "deadline:warn": "soon",
    "backup:stale": "now",
    "backup:failed": "now",
    "backup:fine": "ok",
    "certificate:renew": "now",
    "certificate:unread": "soon",
    "certificate:fine": "ok",
    "disk:full": "soon",
    "mfa:required": "ok",
    "mfa:not_required": "soon",
}


def badge_class(key: str) -> str:
    return LEVEL_CLASS[STATE_LEVELS.get(key, "neutral")]


def deadline_state(left: int, warn_days: int) -> str:
    """A deadline: ran out or within a week "now", in its warning time "soon" (as in accounts.attention)."""
    if left < 7:
        return "deadline:over" if left < 0 else "deadline:week"
    return "deadline:warn" if left <= warn_days else ""


# --- Actions that work on many (ADR-0152, E5) -------------------------------------------------------------------
# Emergency stop, maintenance mode on, pausing a data source for everybody, a medical function on or for everybody,
# the approval rule for building blocks, withdrawing, deactivating or deleting a building block, the medical
# functions of a group: a step of their own that says what happens and whom it concerns, with a number; confirmed by
# typing a word from the content, never by a tick (habituation; Bravo-Lillo et al. 2014). Everything else needs no
# extra confirmation, so that this one stays rare and serious.


def confirmed(request, word) -> bool:
    given = (request.POST.get("confirm_word") or "").strip()
    return bool(given) and given.casefold() == str(word).strip().casefold()


def confirm_step(request, *, title, what, whom, word, button, back, ask=()):
    """The confirmation page; it sends again what was sent, with the typed word. Changes nothing.
    ask: (name, label) of text fields to fill in on this page, e.g. why a source is paused."""
    from django.shortcuts import render

    asked = {name for name, _label in ask}
    fields = [
        (k, v)
        for k in request.POST
        for v in request.POST.getlist(k)
        if k not in ("csrfmiddlewaretoken", "confirm_word", *asked)
    ]
    return render(
        request,
        "administration/_page/confirm.html",
        {
            "title": title,
            "what": what,
            "whom": whom,
            "word": word,
            "button": button,
            "back": back,
            "fields": fields,
            "ask": [(name, label, request.POST.get(name, "")) for name, label in ask],
            "action": request.get_full_path(),
            "wrong": bool(request.POST.get("confirm_word")),
        },
    )
