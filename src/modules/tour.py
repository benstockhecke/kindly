"""
The interactive introductions (ADR-0193): a short tour over the page for a new personal account on its start
page, and one for an administration account on the overview. Each step names what it points at by selectors;
``static/js/tour.js`` shows the steps one after another and marks the first target that is visible (the menu
looks different on a phone and on a laptop). A step whose target is not on the page is shown in the middle, an
``optional`` one is left out.

Four tours: a person, a professional account, a relative's account, the administration. Shown once
(``User.toured``); again with ``?tour=1``, linked as "Show the introduction" in the menu at the name. The last
step of each says so, and ending a tour early leads to that step (request, 2026-12-22.
"""

from __future__ import annotations

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.urls import NoReverseMatch, reverse
from django.utils.translation import gettext as _
from django.utils.translation import pgettext
from django.views.decorators.http import require_POST

PERSON_PAGE = "home"
ADMIN_PAGE = "administration:index"


def _link(*names: str) -> list[str]:
    """Selectors for the menu links to these pages, in the row on top and in the bar of the phone."""
    found = []
    for name in names:
        try:
            url = reverse(name)
        except NoReverseMatch:
            continue
        found += [f'.main-nav a[href="{url}"]', f'.tabbar a[href="{url}"]', f'.site-header a.button[href="{url}"]']
    return found


def _again(text: str, targets: list[str]) -> dict:
    """The last step of every tour: where to find it again. Ending a tour early leads here too (tour.js), so
    nobody leaves it without knowing (request, 2026-12-22."""
    return {"title": _("Finding this introduction again"), "text": text, "targets": targets}


_SECOND = [".main-nav a:nth-of-type(2)", ".tabbar a:nth-of-type(2)"]  # the people, whatever their page is called


def professional_steps(brand: str) -> list[dict]:
    """A professional account (doctor, therapist, trainer, ...): Overview, People, Messages (ADR-0157)."""
    return [
        {
            "title": _("Welcome to %(brand)s") % {"brand": brand},
            "text": _(
                "This account is for accompanying other people. It shows only what each person shares, and only "
                "for as long as they share it. A short tour shows the most important places."
            ),
        },
        {
            "title": _("Overview"),
            "text": _("The start page: who has something new and what waits for an answer. Its tiles can be arranged."),
            "targets": _link("home"),
        },
        {
            "title": pgettext("menu", "People"),
            "text": _(
                "Everyone who shares with this account. Each person decides which areas are visible and can end "
                "the sharing at any time."
            ),
            "targets": _SECOND,
        },
        {
            "title": _("Messages"),
            "text": _("Messages from and to the people accompanied. Not for emergencies."),
            "targets": _link("care:messages"),
            "optional": True,
        },
        {
            "title": _("Account and settings"),
            "text": _("Under “Settings”: the details of the practice, the second factor and the own data."),
            "targets": [".profile-menu > summary"],
        },
        _again(
            _("It is in the menu at the name, at the top right: “Show the introduction”."),
            [".profile-menu > summary"],
        ),
    ]


def relative_steps(brand: str) -> list[dict]:
    """A relative's account: the person or people they care for."""
    return [
        {
            "title": _("Welcome to %(brand)s") % {"brand": brand},
            "text": _(
                "This account is for accompanying someone close. It shows only what that person shares, and only "
                "for as long as they share it."
            ),
        },
        {
            "title": _("Overview"),
            "text": _("The start page: what is new with the people cared for."),
            "targets": _link("home"),
        },
        {
            "title": _("People I care for"),
            "text": _("What each person shares: the areas they chose, nothing else. They can end it at any time."),
            "targets": _SECOND,
        },
        {
            "title": _("Account and settings"),
            "text": _("Under “Settings”: the own name, the password and the second factor."),
            "targets": [".profile-menu > summary"],
        },
        _again(
            _("It is in the menu at the name, at the top right: “Show the introduction”."),
            [".profile-menu > summary"],
        ),
    ]


def person_steps(brand: str) -> list[dict]:
    return [
        {
            "title": _("Welcome to %(brand)s") % {"brand": brand},
            "text": _(
                "A short tour shows where everything is. It takes about a minute, and it can be ended at any time."
            ),
        },
        {
            "title": _("Today"),
            "text": _("The start page. It shows what matters today. Which tiles stand here is up to the person."),
            "targets": _link("home"),
        },
        {
            "title": _("Enter"),
            "text": _(
                "For everything entered by hand: how the day feels, a measurement, a meal, a medication. "
                "One tap away from every page."
            ),
            "targets": _link("entry"),
        },
        {
            "title": _("My data"),
            "text": _("Everything that was measured or entered, with its course over time."),
            "targets": _link("health:index"),
            "optional": True,
        },
        {
            "title": _("My topics"),
            "text": _("The chosen topics, each with a page of its own. Topics can be added or removed at any time."),
            "targets": _link("themes"),
            "optional": True,
        },
        {
            "title": _("Arrange the page"),
            "text": _("Add tiles, move them and change their size. On a phone the tiles stand below each other."),
            "targets": ['button[aria-controls="home-customize"]'],
            "optional": True,
        },
        {
            "title": _("Help for this page"),
            "text": _("Explains in a few sentences the page that is open."),
            "targets": [".help-menu > summary"],
            "optional": True,
        },
        {
            "title": _("Account and settings"),
            "text": _(
                "Under “Settings” are the data sources: connect a watch, a scale or an app there, so that values "
                "arrive by themselves."
            ),
            "targets": [".profile-menu > summary"],
        },
        _again(
            _(
                "It is in the menu at the name, at the top right: “Show the introduction”. Nothing here can be "
                "broken by trying it out. Have a good start."
            ),
            [".profile-menu > summary"],
        ),
    ]


def _admin(name: str) -> list[str]:
    try:
        return [f'#admin-nav a[href="{reverse("administration:" + name)}"]']
    except NoReverseMatch:
        return []


def admin_steps(brand: str, user) -> list[dict]:
    from accounts import admin_nav

    seen = {entry.key for _area, entries in admin_nav.visible(user) for entry in entries}
    steps = [
        (
            None,
            _("Welcome to the administration"),
            _(
                "This account is for administering only; it holds no health data of its own. A short tour shows "
                "the most important places."
            ),
        ),
        (
            "overview",
            _("Overview"),
            _("Shows at a glance whether everything runs and what waits to be done."),
        ),
        (
            "invitations",
            _("Invitations"),
            _(
                "Nobody can sign up alone. People are invited here, by mail or with a link. For health data of "
                "one's own, invite oneself as a person, with another email address."
            ),
        ),
        ("users", _("Accounts"), _("Everyone who has an account, and the state of each account.")),
        (
            "blocks",
            _("Building blocks and themes"),
            _("Which topics and building blocks people can switch on for themselves."),
        ),
        (
            "medical",
            _("Medical functions"),
            _(
                "Functions close to medicine. Read what each one means before allowing it: %(brand)s is not a "
                "medical device."
            )
            % {"brand": brand},
        ),
        (
            "system",
            _("System"),
            _("The version, the storage and the last backup. A missing backup shows here."),
        ),
        (
            "service_keys",
            _("Access to services"),
            _("Keys for services that need one from whoever runs %(brand)s.") % {"brand": brand},
        ),
        ("mails", _("Mails"), _("Whether sending mail works: a test mail can be sent from here.")),
        (
            "security",
            _("Security settings"),
            _("The rules for passwords, the second factor and how long a session lasts."),
        ),
    ]
    return [
        *(
            {"title": title, "text": text, **({"targets": _admin(_URL.get(key, key))} if key else {})}
            for key, title, text in steps
            if key is None or key in seen
        ),
        _again(
            _("It is in the menu at the name, at the top right: “Show the introduction”."),
            [".admin-account > summary"],
        ),
    ]


# the entries whose address is not named like their key
_URL = {"overview": "index"}


def _labels() -> dict:
    return {
        "next": _("Next"),
        "back": _("Back"),
        "skip": _("End the tour"),
        "finish": _("Done"),
        "understood": _("Got it"),
        "count": _("Step {n} of {m}"),
        "name": _("Introduction"),
    }


def _steps(user, brand: str, admin: bool) -> list[dict]:
    if admin:
        return admin_steps(brand, user)
    if user.accompanies:
        return relative_steps(brand) if user.is_relative else professional_steps(brand)
    return person_steps(brand)


def context(request) -> dict:
    """For base.html: the tour of this page, if it is to be shown now."""
    user = getattr(request, "user", None)
    match = getattr(request, "resolver_match", None)
    if user is None or not user.is_authenticated or match is None:
        return {}
    page = match.view_name
    admin = bool(user.is_staff or user.is_superuser)
    if page != (ADMIN_PAGE if admin else PERSON_PAGE):
        return {}
    if not admin and getattr(user, "acting_for", None):  # acting for someone else: their page, not a tour
        return {}
    if not admin and user.accompanies and not user.accompanying_approved:
        return {}  # a professional account under review has no menu yet; the tour comes with it
    if user.toured and request.GET.get("tour") != "1":
        return {}
    from core.brand import name

    brand = name()
    return {
        "tour": {
            "steps": _steps(user, brand, admin),
            "labels": _labels(),
            # without the menu (a second factor is still missing, the guided start) the tour waits
            "anchor": "#admin-nav, .admin-menu-button" if admin else ".main-nav a, .tabbar a",
        }
    }


@login_required
@require_POST
def done(request):
    """The tour was seen to its end or ended by the person: not again by itself."""
    if not request.user.toured:
        request.user.toured = True
        request.user.save(update_fields=["toured"])
    return HttpResponse(status=204)
