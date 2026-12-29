"""
The information architecture (ADR-0167): every page of a person has one place; each menu holds one kind of thing;
"More" is the same on the phone and the desktop; the messages are in the head. Synthetic people only.
"""

from __future__ import annotations

import re

import pytest
from django.test import Client
from django.urls import URLResolver, get_resolver, reverse

from conftest import login
from test_messages import share

pytestmark = pytest.mark.django_db(databases=["default", "data"])

# Parts of the site with a navigation of their own, or none: (prefix, why)
OTHER_PARTS = (
    ("/accounts/", "allauth: sign-in and the security pages (these are placed under the settings by name)"),
    ("/api/", "the app's interface, no page"),
    ("/admin/", "Django's technical administration"),
    ("/administration/", "kindly's administration, its own navigation (ADR-0152)"),
    ("/s/", "a guest's view of a share"),
    ("/fuer/", "public pages"),
    ("/mcp", "an outside advisor's interface (ADR-0191)"),
    ("/o/", "an outside advisor's sign-in; the consent page belongs to it (ADR-0191)"),
    ("/.well-known/", "what a client reads about the sign-in (ADR-0191)"),
)
# Addresses that are no page of a person: url name -> why
NO_PAGE = {
    "service_worker": "a script",
    "offline": "the page without a network",
    "offline_app": "the app without a network (ADR-0163)",
    "version": "the running version, for the deployment",
    "favicon": "an icon",
    "privacy": "public",
    "imprint": "public",
    "consent": "before the person's pages, once",
    "welcome": "the guided start shows no menu (UXP-16)",
    "start_topic": "an entrance that leads on to a topic",
    "invite_link": "an invitation, leads on to sign-up",
    "session_keep_alive": "POST: keeps the session",
    "tour_done": "POST: the interactive introduction was seen (ADR-0193)",
    "dismiss": "POST: closes an announcement",
    "save": "POST: the old start page form",
    "add": "POST: the old start page form",
    "settings": "POST: a widget's settings; the assistant's interface (JSON)",
    "entry": "POST: a quick entry",
    "soreness": "POST: muscle soreness",
    "proxy_end": "POST: ends acting for someone",
    "training_feel": "POST",
    "axes": "POST: a chart's axis",
    "separate": "POST",
    "join": "POST",
    "own_delete": "POST",
    "lab_delete": "POST",
    "delete": "POST: a diary entry",
    "topics": "redirects to the settings (modules)",
    "early_toggle": "POST",
    "submit": "POST: a report from the beta",
    "state": "the assistant's interface (JSON)",
    "send": "the assistant's interface (JSON)",
    "message": "the assistant's interface (JSON)",
    "confirm": "the assistant's interface (JSON)",
    "decline": "the assistant's interface (JSON)",
    "nudge": "the assistant's interface (JSON)",
    "seen": "the assistant's interface (JSON)",
    "stop": "the assistant's interface (JSON)",
    "picture": "a photo in the assistant's chat",
}
SAMPLE = {"int": "1", "str": "x", "uuid": "00000000-0000-0000-0000-000000000001", "slug": "x", "path": "x"}


@pytest.fixture
def alice(make_user):
    return make_user("alice@example.com")


@pytest.fixture
def doc(make_user):
    user = make_user("doc@example.com", kind="professional")
    user.profession, user.first_name, user.review = "doctor", "Dr. Synthetic", "approved"
    user.save()
    return user


def _routes(patterns, prefix=""):
    for p in patterns:
        if isinstance(p, URLResolver):
            yield from _routes(p.url_patterns, prefix + str(p.pattern))
        else:
            yield prefix + str(p.pattern), p


def test_every_page_of_a_person_has_a_place():
    from modules.nav import locate

    lost = []
    for route, pattern in _routes(get_resolver().url_patterns):
        if route.startswith("^") or "(?P" in route:
            continue  # the diary's old addresses: redirects
        path = "/" + re.sub(r"<(?:(\w+):)?\w+>", lambda m: SAMPLE.get(m.group(1) or "str", "x"), route)
        if path.startswith(tuple(prefix for prefix, _why in OTHER_PARTS)) or pattern.name in NO_PAGE:
            continue
        if locate(path) == (None, None):
            lost.append((path, pattern.name))
    assert lost == [], "give each page a place in modules/nav.py (ADR-0167), or a reason in NO_PAGE"


def _page(client, url="/"):
    return client.get(url).content.decode()


def _part(page, start, end="</details>"):
    return page.split(start, 1)[1].split(end, 1)[0]


def _links(html):
    return {link for link in re.findall(r'href="(/[^"]*)"', html) if not link.startswith("/static/")}


def test_the_profile_menu_holds_only_the_account_and_more_is_the_same_everywhere(make_user):
    make_user("ann@example.com", modules=["meds", "diary", "visit", "plan", "goals"])
    client = Client()
    login(client, "ann@example.com")
    page = _page(client)
    profile = _links(_part(page, 'class="profile-menu-body"'))
    # and the introduction of the start page, to see it again (ADR-0193)
    tour = reverse("home") + "?tour=1"
    assert profile <= {reverse("personal_settings"), reverse("account_logout"), tour}, profile
    phone = _links(_part(page, 'class="tabbar-more-body"'))
    desktop = _links(_part(page, 'class="main-more-body"'))
    row = _links(_part(page, 'class="main-nav"', 'class="main-more"'))
    assert desktop == phone - row  # the same block, without what the row holds
    assert {reverse("meds:index"), reverse("documents:index"), reverse("people")} <= desktop
    assert (profile & phone) == {reverse("personal_settings")}  # nothing else in two menus
    assert page.count("data-feedback-open") == 1  # "Report a bug" in the head only (E8)
    assert len(re.findall(r"<a |<button ", _part(page, 'class="tabbar-more-body"'))) <= 8 + 2  # 8 and the numbers


def test_no_crisis_hints_unless_switched_on(make_user):
    """request, 2026-12-12: "Diese ganzen Hinweise auf Krisentelefon … will ich erst einmal nicht haben." """
    make_user("cy@example.com", modules=["crisis", "skills"])
    client = Client()
    login(client, "cy@example.com")
    page = _page(client)
    assert 'class="crisis-link"' not in page and "tel:08001110111" not in page
    assert 'class="help-menu"' in page  # "Help" is the help of the page now
    assert "Was heute ansteht" in _part(page, 'class="help-menu-body"', "</div>")


def test_the_crisis_link_is_not_called_help(make_user, settings):
    settings.KINDLY_CRISIS_HINTS = True  # the crisis hints, when switched on
    make_user("cy@example.com", modules=["crisis", "skills"])
    client = Client()
    login(client, "cy@example.com")
    link = _part(_page(client), 'class="crisis-link"', "</a>")
    assert '<span class="crisis-short">Krisenhilfe</span>' in link
    assert re.search(r">\s*Hilfe\s*<", link) is None


def test_more_is_marked_on_a_place_under_it_and_settings_show_their_bar(make_user):
    make_user("di@example.com", modules=["meds"])
    client = Client()
    login(client, "di@example.com")
    meds = _page(client, reverse("meds:index"))
    assert '<summary class="is-current">' in _part(meds, 'class="main-more"', "</summary>") + "</summary>"
    assert f'href="{reverse("meds:index")}" aria-current="page"' in _part(meds, 'class="main-more-body"')
    assert reverse("meds:supplements") in _part(meds, 'class="hub-tabs"', "</nav>")  # one place, two tabs (E5)
    for url in (reverse("sources:index"), reverse("address_choice"), reverse("assistant:settings")):
        page = _page(client, url)
        bar = _part(page, 'class="settings-nav"', "</nav>")
        assert f'href="{url}" aria-current="page"' in bar, url
    assert 'class="is-current"' not in _part(_page(client), 'class="main-more"', "</summary>")  # home: nothing


def test_the_messages_are_in_the_head_with_the_number_unread(alice, doc):
    client = Client()
    login(client, "alice@example.com")
    assert 'class="messages-link' not in _page(client)  # no share with messages yet
    s = share(alice, doc)
    pro = Client()
    login(pro, "doc@example.com")
    for text in ("Synthetic one", "Synthetic two"):
        pro.post(reverse("care:message_thread", args=[s.pk]), {"text": text})
    head = _part(_page(client), 'class="messages-link', "</a>")
    assert 'aria-label="Nachrichten, 2 ungelesen"' in head and '<span class="due-dot">2</span>' in head
    page = _page(client, reverse("sharing:messages"))
    assert 'aria-current="page"' in _part(page, 'class="messages-link', ">")
    assert 'class="hub-tabs"' not in page  # not a tab of "My shares" any more


def _hrefs(html):
    """The links in their order, without the icons."""
    return [link for link in re.findall(r'href="(/[^"]*)"', html) if not link.startswith("/static/")]


def test_the_person_arranges_the_menu_themselves(make_user):
    """ADR-0178 (request, 2026-12-14: a place stands in the row or under "More", in the person's own order."""
    from modules import nav

    user = make_user("mo@example.com", modules=["meds", "diary", "analysis", "plan"])
    user.view_mode = "full"
    user.save(update_fields=["view_mode"])
    client = Client()
    login(client, "mo@example.com")

    def bar(page):
        return _hrefs(_part(page, 'class="tabbar"', '<details class="tabbar-more"'))

    assert nav.layout(user) == (list(nav.DEFAULT_BAR), ["meds", "records", "people", "assistant"])
    assert bar(_page(client)) == [reverse("home"), reverse("themes"), reverse("entry"), reverse("health:index")]
    url = reverse("modules:menu")
    page = _page(client, url)
    assert "Menü" in _part(page, 'class="settings-nav"', "</nav>")  # found in the settings
    assert page.count('name="move" value="more"') == 5 and page.count('name="move" value="bar" class') == 4

    # the medications into the row: it is full, so first the plan under "More"
    client.post(url, {"place": "meds", "move": "bar"})
    user.refresh_from_db()
    assert not user.nav_layout
    client.post(url, {"place": "plan", "move": "more"})
    client.post(url, {"place": "meds", "move": "bar"})
    for _step in range(4):
        client.post(url, {"place": "meds", "move": "up"})
    user.refresh_from_db()
    assert nav.layout(user) == (
        ["meds", "today", "themes", "data", "insights"],
        ["plan", "records", "people", "assistant"],
    )
    page = _page(client)
    assert bar(page) == [reverse("meds:index"), reverse("home"), reverse("entry"), reverse("themes")]
    phone = _hrefs(_part(page, 'class="tabbar-more-body"'))
    # under "More" on the phone: the rest of the row, then the person's list
    assert phone[:5] == [
        reverse("health:index"),
        reverse("analysis:index"),
        reverse("planner:week"),
        reverse("documents:index"),
        reverse("people"),
    ]
    desktop = _links(_part(page, 'class="main-more-body"'))
    assert reverse("planner:week") in desktop and reverse("meds:index") not in desktop
    # the plan's pages mark "More" now, on the desktop too
    assert 'class="is-current"' in _part(_page(client, reverse("planner:week")), 'class="main-more"', "</summary>")

    # the last place stays in the row; unknown keys and moves change nothing
    for key in ("meds", "today", "themes", "data", "insights"):
        client.post(url, {"place": key, "move": "more"})
    assert bar(_page(client)) == [reverse("analysis:index"), reverse("entry")]
    before = user.__class__.objects.get(pk=user.pk).nav_layout
    client.post(url, {"place": "settings", "move": "bar"})
    client.post(url, {"place": "meds", "move": "sideways"})
    assert user.__class__.objects.get(pk=user.pk).nav_layout == before

    client.post(url, {"move": "reset"})
    user.refresh_from_db()
    assert user.nav_layout == {} and nav.layout(user)[0] == list(nav.DEFAULT_BAR)
    # what is stored is cleaned: no place twice, none unknown, a new place where it stands by default
    user.nav_layout = {"bar": ["plan", "plan", "nonsense", 7], "more": ["today"]}
    assert nav.layout(user) == (
        ["plan"],
        ["today", "themes", "data", "insights", "meds", "records", "people", "assistant"],
    )


def test_dragging_sends_the_whole_order_of_the_menu(make_user):
    """request, 2026-12-14: "ziehen mit dem Finger". The page's script sends both lists at once; the server takes them
    only when they name every place once, the row is not empty and not too long."""
    from modules import nav

    user = make_user("drag@example.com", modules=["meds", "diary", "analysis", "plan"])
    client = Client()
    login(client, "drag@example.com")
    page = client.get(reverse("modules:menu")).content.decode()
    assert "data-menu-grip" in page and "js/menu.js" in page
    row, rest = nav.layout(user)
    shown = [*row, *rest]
    new_row, new_rest = [rest[0], row[0]], [*row[1:], *rest[1:]]
    client.post(reverse("modules:menu"), {"move": "order", "row": ",".join(new_row), "rest": ",".join(new_rest)})
    user.refresh_from_db()
    assert nav.layout(user) == (new_row, new_rest)
    for bad_row, bad_rest in (([], shown), (shown, []), (new_row, new_rest[1:]), ([*new_row, "nonsense"], new_rest)):
        client.post(reverse("modules:menu"), {"move": "order", "row": ",".join(bad_row), "rest": ",".join(bad_rest)})
        user.refresh_from_db()
        assert nav.layout(user) == (new_row, new_rest)


def test_the_assistant_is_a_place_of_the_menu_third_in_the_row_once_set_up(make_user):
    """ADR-0186 (request, 2026-12-14: "jederzeit mit einem Klick aufrufen, egal auf welchem Gerät"): before it is set up
    at the end of "More"; once set up third in the row, so on the phone in the bar; dragged like any place."""
    from modules import nav

    user = make_user("helper@example.com", modules=["diary"])
    client = Client()
    login(client, "helper@example.com")
    row, rest = nav.layout(user)
    assert rest[-1] == "assistant" and "assistant" not in row
    page = client.get(reverse("home")).content.decode()
    assert "data-assistant-launch" in page and "head-assistant" not in page  # under "More", no head button yet

    user._kindly_assistant_ready = True
    row, rest = nav.layout(user)
    assert row[2] == "assistant" and len(row) == nav.BAR_MAX and "assistant" not in rest
    user.nav_layout = {"bar": ["today", "data", "insights", "plan"], "more": ["themes"]}  # an order from before
    assert nav.layout(user)[0] == ["today", "data", "assistant", "insights", "plan"]
    user.nav_layout = {"bar": ["today", "data"], "more": ["themes", "assistant"]}  # moved away by the person: stays
    assert "assistant" not in nav.layout(user)[0]
