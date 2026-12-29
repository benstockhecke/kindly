"""
The guided start after signing up (ADR-0079, reordered by the design review of 2026-12-08, DR-03): three short
steps for a new personal account, then the start page.

1. What concerns you right now: the areas of life as a few large cards; the packages of an area appear when it
   is opened ("Getting started" always).
2. Where the data should come from: the sources that fit the chosen packages first, by how common they are
   (watch, food diary, sleep device; task apps last), with their logos; the others folded away.
3. Done: what is switched on, links to connect the chosen sources, and kindly's three promises.

Every step can be skipped ("Later"); the start page then works as before. The start counts as done once the
packages are chosen (UXP-02). Shown once: ``User.welcomed``.
"""

from __future__ import annotations

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _

SESSION_KEY = "kindly_welcome_sources"
PACKAGES_KEY = "kindly_welcome_packages"
from core.modules import START_TOPIC as START_KEY  # noqa: E402 - the topic a person came for (Zielgruppen Z0.1)

OWN = "own"  # "I enter my values myself"
# The sources that fit a package, and the order by how common they are: watches first, then food diaries and the
# sleep device, task and calendar apps last (DR-03: the first choice used to be ClickUp).
WATCHES, FOOD = ("garmin", "polar"), ("fddb", "yazio")
PACKAGE_SOURCES = {
    "sleep": ("resmed", *WATCHES),
    "sleepcare": WATCHES,
    "stress": WATCHES,
    "menopause": WATCHES,
    "men": WATCHES,
    "fitness": (*WATCHES, "hevy"),
    "weight": (*FOOD, *WATCHES),
    "underweight": FOOD,
    "eating": FOOD,
    "bloodpressure": WATCHES,
    "alcohol": (*WATCHES, *FOOD),
    "adhd": ("gcal", "outlook", "todoist", "clickup", *WATCHES),
    "energy": WATCHES,
    "smokefree": WATCHES,
    "shiftwork": (*WATCHES, "gcal", "outlook"),
    "glucose": ("dexcom", "libreview", *WATCHES),
    "depression": ("habitify",),
    "chronic": ("gcal", "outlook", "todoist"),
    "support": ("todoist", "gcal"),
    "insight": (*WATCHES, *FOOD),
}
COMMON = (
    "garmin",
    "polar",
    "fddb",
    "yazio",
    "resmed",
    "hevy",
    "habitify",
    "weather",
    "kachelmann",
    "demo",
    "gcal",
    "outlook",
    "todoist",
    "clickup",
)


def needed(user) -> bool:
    return (
        user.is_authenticated
        and not user.welcomed
        and not user.accompanies
        and not user.is_staff
        and not user.is_superuser
    )


def _sources():
    from sources import registry

    return [a for a in registry.all_adapters() if a.listed and (a.source != "demo" or settings.KINDLY_DEMO_SOURCE)]


def start(request, key):
    """``/start/<topic>/``: the entrance of one topic, for a landing page or an invitation (Zielgruppen Z0.1).

    Signed in: that topic is switched on and opened (a new account goes on with the guided start, the topic
    already chosen). Not signed in: the topic is noted in the session and kept through sign-up or sign-in; with
    ``?invite=<token>`` the invitation link is noted as well (ADR-0073), so it works without public sign-up."""
    from django.http import Http404

    from accounts import invite_links

    from . import service
    from .registry import offered_packages

    if key == "start" or key not in offered_packages():
        raise Http404
    user = request.user
    if not user.is_authenticated:
        request.session[START_KEY] = key
        token = request.GET.get("invite", "")
        if token:
            return invite_links.accept(request, token)
        if settings.KINDLY_SIGNUP_OPEN or invite_links.pending(request):
            return redirect("account_signup")
        return redirect(f"{reverse('account_login')}?next={reverse('start_topic', args=[key])}")
    if user.accompanies or user.is_staff or user.is_superuser:
        return redirect("home")
    service.add_package(user, key)
    request.session.pop(START_KEY, None)
    if needed(user):  # a new account: the topic is the choice of the first step, on to the sources
        service.add_package(user, "start")
        user.welcomed = True
        user.save(update_fields=["welcomed"])
        request.session[PACKAGES_KEY] = ["start", key]
        return redirect(f"{reverse('welcome')}?step=sources")
    from .themes import BY_KEY

    theme = BY_KEY.get(key)
    return redirect(theme.url_name if theme else "themes")


def _done(request, user) -> None:
    user.welcomed = True
    user.save(update_fields=["welcomed"])
    request.session.pop(SESSION_KEY, None)
    request.session.pop(PACKAGES_KEY, None)


def _ordered(sources):
    rank = {key: i for i, key in enumerate(COMMON)}
    return sorted(sources, key=lambda a: (rank.get(a.source, len(COMMON)), str(a.label)))


@login_required
def welcome(request):
    from sources.modules import icon, logo

    from . import service
    from .registry import GROUPS, PACKAGES
    from .views import CONSENT_MODULE, _consent_text

    user = request.user
    step = request.GET.get("step", "topics")
    chosen = request.session.get(PACKAGES_KEY)
    if not needed(user) and not (step in ("sources", "done") and chosen is not None):
        return redirect("home")
    if request.method == "POST":
        if request.POST.get("action") == "later":
            _done(request, user)
            return redirect("home")
        if step == "topics":
            from .registry import offered_packages

            picked = [k for k in request.POST.getlist("package") if k in offered_packages(user) or k == "start"]
            request.session.pop(START_KEY, None)
            if "start" not in picked:
                picked.insert(0, "start")
            needs_consent = any(CONSENT_MODULE in PACKAGES[k].modules for k in picked)
            if needs_consent and not request.POST.get("consent"):
                messages.error(request, _("Please confirm the note about urges for the module “Skills and tension”."))
                return redirect(f"{reverse('welcome')}?step=topics")
            for key in picked:
                service.add_package(user, key)
            # done here: the rest is information and links, and whoever leaves it for a source in a new tab must
            # not get the whole start again (UXP-02)
            user.welcomed = True
            user.save(update_fields=["welcomed"])
            request.session[PACKAGES_KEY] = picked
            return redirect(f"{reverse('welcome')}?step=sources")
        if step == "sources":
            known = {a.source for a in _sources()} | {OWN}
            request.session[SESSION_KEY] = [s for s in request.POST.getlist("source") if s in known]
            return redirect(f"{reverse('welcome')}?step=done")
        if step == "done":
            _done(request, user)
            return redirect("home")
    context = {"step": step, "own": OWN}
    if step == "topics":
        from .registry import featured, offered_packages

        came_for = request.session.get(START_KEY)
        first = featured(came_for)  # at most six (MD-01, Zielgruppen Z0.1); the rest under "More topics"
        offered = offered_packages(user)
        groups = []
        for key, group in GROUPS.items():
            items = [p for p in offered.values() if p.group == key and p.key not in first]
            if items:
                groups.append({"group": group, "packages": items})
        context.update(
            start=PACKAGES["start"],
            featured=[offered[k] for k in first],
            groups=groups,
            chosen=chosen or ([came_for] if came_for else []),
            consent_text=_consent_text(),
            consent_module=CONSENT_MODULE,
        )
    rows = [{"adapter": a, "logo": logo(a.source), "icon": icon(a.source)} for a in _ordered(_sources())]
    if step == "sources":
        fitting = {s for k in (chosen or []) for s in PACKAGE_SOURCES.get(k, ())}
        context.update(
            fitting=[r for r in rows if r["adapter"].source in fitting],
            others=[r for r in rows if r["adapter"].source not in fitting],
            picked=request.session.get(SESSION_KEY, []),
        )
    if step == "done":
        picked = request.session.get(SESSION_KEY, [])
        context.update(
            packages=[PACKAGES[k] for k in (chosen or []) if k in PACKAGES],
            connect=[r["adapter"] for r in rows if r["adapter"].source in picked],
        )
    context["focus_mode"] = True  # the guided start: no menu, no tab bar, no chat button (UXP-16)
    return render(request, "accounts/welcome.html", context)
