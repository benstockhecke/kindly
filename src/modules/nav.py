"""
The navigation (ADR-0059): five places by task, not by kind of data, and
one action that is always there.

    Heute (today)  ·  Meine Themen (themes)  ·  Meine Daten (data)  ·  Auswertungen (insights)  ·  Plan   + Eintragen

"Meine Themen" took the place of "Hilfen" (ADR-0067). ADR-0167 (information architecture): every menu holds one
kind of thing. The row holds the places used most; "More" (phone and desktop alike) the others in groups; the head
what needs attention (messages); the profile menu only the account; the settings everything set up once. Every
page of a person belongs to exactly one place, and that place is marked.

Every page belongs to a place and a tab; a tab shows only when one of its
modules is on (ADR-0058), advanced tabs only in the detailed view. The
places themselves are always there; on a phone the first three, the action
and "more" form a bar at the bottom.
"""

from __future__ import annotations

from dataclasses import dataclass

from django.urls import Resolver404, resolve, reverse
from django.utils.translation import gettext_lazy as _
from django.utils.translation import pgettext_lazy

from .help import help_for
from .themes import THEMES


@dataclass(frozen=True)
class Tab:
    key: str
    label: object
    icon: str
    url: str  # url name
    pages: tuple  # "namespace:name" or "namespace:*"
    modules: tuple = ()  # any of them on; empty: always
    advanced: bool = False
    # A tab that groups several pages: (label, url name, pages, modules,
    # advanced) each. The tab leads to the first one shown; on its pages a
    # second, small row switches between them.
    subs: tuple = ()
    show: object = None  # a test of the modules that are on, instead of ``modules``

    def __post_init__(self):
        if self.subs and not self.pages:
            object.__setattr__(self, "pages", tuple(p for sub in self.subs for p in sub[2]))


@dataclass(frozen=True)
class Place:
    key: str
    label: object
    icon: str
    url: str
    tabs: tuple
    pages: tuple = ()
    # ADR-0167: "row" (the main row; on a phone the first three, the rest under "More"), "more" (under "More"),
    # "header" (an icon in the head), "settings" (the settings, with their own bar)
    where: str = "row"
    # the word in the phone's tab bar, where five labels share 390 px (DR-06)
    short: object = None
    # opens the assistant's window instead of a page (request, 2026-12-14: "jederzeit mit einem Klick aufrufen");
    # without the window (no script, not allowed) the link leads to its settings
    launch: bool = False


# The pages of the settings: "*" at the end stands for any page whose name begins so.
SETTINGS_PAGES = (
    "personal_settings",
    "address_choice",
    "notification_settings",
    "profile_picture",
    "view_mode",
    "practice",
    "care:packages",
    "modules:*",
    "sources:*",
    "offline_setup",
    "assistant:settings",
    "account_email",
    "account_change_password",
    "account_set_password",
    "mfa_*",
    "usersessions_list",
    "security_log",
    "this_device",
    "export_data",
    "export_download",
    "delete_account",
    "profile_switch",
)

PLACES = (
    Place("today", _("Today"), "house", "home", (), pages=("home",)),
    # My topics (ADR-0067): a tab per topic the person chose, and the crisis
    # plan; one topic alone leads straight to its page.
    Place(
        "themes",
        _("My topics"),
        "heart-handshake",
        "themes",
        short=_("Topics"),
        tabs=(
            *(Tab(t.key, t.title, t.icon, t.url_name, (t.url_name, *t.pages), show=t.shown) for t in THEMES),
            Tab("crisis", _("Crisis plan"), "life-buoy", "mind:crisis", ("mind:crisis",), ("crisis",)),
        ),
        pages=("themes", "help"),
    ),
    # ADR-0119 (request, 2026-12-08: everything that comes in, measured or entered, under "My data";
    # what kindly makes of it under "Insights"; what the person plans under "Plan".
    Place(
        "data",
        _("My data"),
        "heart-pulse",
        "health:index",
        short=_("Data"),
        tabs=(
            Tab(
                "measured",
                _("Measurements"),
                "heart-pulse",
                "health:index",
                (),
                subs=(
                    (
                        _("Overview"),
                        "health:index",
                        ("health:index", "health:concept", "health:month", "health:source_order", "health:linking"),
                        (),
                        False,
                    ),
                    (_("Sleep"), "health:nights", ("health:nights", "health:night"), ("sleep", "cpap"), False),
                    (_("Training"), "health:trainings", ("health:trainings",), ("training",), False),
                    (_("Nutrition"), "health:meals", ("health:meals", "analysis:energy"), ("nutrition",), False),
                    (_("Habits"), "health:habits", ("health:habits",), ("habits",), False),
                    (
                        _("Laboratory"),
                        "health:lab",
                        ("health:lab", "health:lab_edit", "health:lab_new"),
                        ("lab",),
                        False,
                    ),
                ),
            ),
            Tab(
                "entries",
                _("Entries"),
                "notebook-pen",
                "mind:history",
                (),
                subs=(
                    (_("Diary"), "mind:history", ("mind:history", "mind:day", "mind:overview"), ("diary",), False),
                    (_("Weekly card"), "mind:week", ("mind:week",), ("diary",), False),
                    (
                        _("Questionnaires"),
                        "questionnaires:index",
                        ("questionnaires:index", "questionnaires:result"),
                        ("questionnaires",),
                        False,
                    ),
                    (_("All entries"), "health:entries", ("health:entries",), (), False),
                ),
            ),
        ),
    ),
    Place(
        "insights",
        _("Insights"),
        "chart-spline",
        "analysis:index",
        short=_("Insights"),
        tabs=(
            Tab(
                "analyses",
                _("Analyses"),
                "chart-spline",
                "analysis:index",
                ("analysis:*",),
                ("analysis",),  # in both views (ADR-0169)
            ),
            Tab(
                "experiments",
                _("Self-experiments"),
                "flask-conical",
                "goals:experiments",
                ("goals:experiments",),
                ("goals",),
            ),
        ),
    ),
    Place(
        "plan",
        pgettext_lazy("navigation", "Plan"),
        "calendar",
        "planner:week",
        (
            Tab("week", _("Week"), "calendar", "planner:week", ("planner:*",)),
            Tab("tasks", _("Tasks"), "list-checks", "careplan:index", ("careplan:*",), ("plan",)),
            Tab("goals", _("Goals"), "target", "goals:index", ("goals:index",), ("goals",)),
            Tab("reminders", _("Reminders"), "bell", "reminders:index", ("reminders:*",)),
        ),
    ),
    # Medications and supplements (ADR-0167, E5): one place with two tabs; both hang on the module "meds" and always
    # appear together. Supplements stay apart as a tab, a list and a heading of their own (request, 2026-12-07.
    Place(
        "meds",
        _("Medications"),
        "pill",
        "meds:index",
        (
            Tab("meds", _("Medications"), "pill", "meds:index", ("meds:index", "meds:photo"), ("meds",)),
            Tab("supplements", _("Supplements"), "leaf", "meds:supplements", ("meds:supplements",), ("meds",)),
        ),
        where="more",
    ),
    # Records (request, 2026-12-07: not part of planning; in the menu on the right
    Place(
        "records",
        _("Records"),
        "folder-heart",
        "documents:index",
        (
            Tab("documents", _("Documents"), "file-text", "documents:index", ("documents:*", "folder")),
            Tab("visit", _("Report"), "notebook-pen", "visit:report", ("visit:report",), ("visit",)),
            Tab("emergency", _("Emergency card"), "siren", "visit:emergency", ("visit:emergency",), ("emergency",)),
        ),
        where="more",
    ),
    Place(
        "people",
        _("People"),
        "users",
        "people",
        (
            Tab("overview", _("Overview"), "users", "people", ("people",)),
            Tab("contacts", _("Address book"), "contact", "contacts:index", ("contacts:*",)),
            Tab("sharing", _("My shares"), "share-2", "sharing:index", ("sharing:*",)),
            Tab("received", _("Shared with me"), "user-check", "care:index", ("care:*",)),
        ),
        where="more",
    ),
    # The assistant (request, 2026-12-14: a place like the others, to drag into the row; it opens the chat window
    Place("assistant", _("Assistant"), "sparkles", "assistant:settings", (), where="more", launch=True),
    # ADR-0167, E4: the messages are no share; an icon in the head with the number unread
    Place(
        "messages",
        _("Messages"),
        "message-square-text",
        "sharing:messages",
        (),
        pages=("sharing:messages", "sharing:message_thread", "sharing:message_switch"),
        where="header",
    ),
    # ADR-0167, E9: everything set up once; the addresses stay where they were (E11)
    Place(
        "settings",
        _("Settings"),
        "settings",
        "personal_settings",
        (),
        pages=SETTINGS_PAGES,
        where="settings",
    ),
)
ENTRY_PAGES = (
    "entry",
    "health:own",
    "mind:diary",
    "mind:moment",
    "mind:review",
    "health:lab_new",
    "questionnaires:fill",
    "illness:index",
)


TOPIC_TABS = 5  # more topics than this: a switch instead of a row of tabs

# --- The person's own order (ADR-0178) ---------------------------------------------------------------------------
#
# Which places stand in the row and which under "More", and in which order, is the person's choice
# (``User.nav_layout``: {"bar": [keys], "more": [keys]}). The row holds up to BAR_MAX places; the phone's bar shows
# the first PHONE_BAR of them next to "Enter" and "More", the others lead the list under "More" there.

MOVABLE = tuple(p.key for p in PLACES if p.where in ("row", "more"))
DEFAULT_BAR = tuple(p.key for p in PLACES if p.where == "row")
BAR_MAX, PHONE_BAR = 5, 3
UP, DOWN, TO_BAR, TO_MORE, RESET = "up", "down", "bar", "more", "reset"


ASSISTANT_AT = 2  # once set up, the assistant stands third in the row: on the phone in the bar, at the thumb


def assistant_ready(user) -> bool:
    """The assistant is set up (a key, a second factor): then it is one tap away (request, 2026-12-14, ADR-0186)."""
    found = getattr(user, "_kindly_assistant_ready", None)
    if found is None:
        from assistant.views import _ready, has_second_factor, settings_of

        found = bool(_ready(settings_of(user.subject_id)) and has_second_factor(user)) if user.subject_id else False
        user._kindly_assistant_ready = found
    return found


def layout(user) -> tuple[list[str], list[str]]:
    """(row, more): the keys of the places in the person's order. Anything stored that is no place is left out;
    a place the stored order does not know (added later) goes where it stands by default; the assistant, once set
    up, third in the row (ADR-0186), before that at the end of "More"."""
    stored = getattr(user, "nav_layout", None)
    stored = stored if isinstance(stored, dict) else {}

    def keys(name) -> list[str]:
        found = stored.get(name)
        return [k for k in found if isinstance(k, str)] if isinstance(found, list) else []

    bar, more = [], []
    for target, wanted in ((bar, keys("bar")), (more, keys("more"))):
        for key in wanted:
            if key in MOVABLE and key not in bar and key not in more:
                target.append(key)
    for key in MOVABLE:
        if key not in bar and key not in more:
            if key == "assistant" and assistant_ready(user):
                bar.insert(min(ASSISTANT_AT, len(bar)), key)
            else:
                (bar if key in DEFAULT_BAR and not stored else more).append(key)
    return bar[:BAR_MAX], bar[BAR_MAX:] + more


def put(user, row: list[str], rest: list[str], shown=MOVABLE) -> bool:
    """The whole order at once, as dragging leaves it: ``row`` and ``rest`` name every place ``shown`` to the person
    exactly once. Places hidden from the person keep their list and stand at its end. False (and nothing changes)
    when that is not so, the row would be empty or would hold more than it can."""
    bar, more = layout(user)
    shown = [k for k in (*bar, *more) if k in shown]
    if sorted([*row, *rest]) != sorted(shown) or not row:
        return False
    new_bar = [*row, *(k for k in bar if k not in shown)]
    if len(new_bar) > BAR_MAX:
        return False
    new_more = [*rest, *(k for k in more if k not in shown)]
    if (new_bar, new_more) != (bar, more):
        user.nav_layout = {"bar": new_bar, "more": new_more}
        user.save(update_fields=["nav_layout"])
    return True


def arrange(user, key: str, action: str, shown=MOVABLE) -> bool:
    """Moves one place: a step up or down among the places ``shown`` to the person (a hidden one in between is
    passed over), into the row (at its end) or under "More" (at the top); RESET brings the order of ADR-0167 back.
    False: nothing to move (unknown, already at the edge, the row full, the last place of the row)."""
    if action == RESET:
        changed = bool(user.nav_layout)
        user.nav_layout = {}
    else:
        bar, more = layout(user)
        here = bar if key in bar else more if key in more else None
        if here is None:
            return False
        at = here.index(key)
        if action in (UP, DOWN):
            step = -1 if action == UP else 1
            to = at + step
            while 0 <= to < len(here) and here[to] not in shown:
                to += step
            if not 0 <= to < len(here):
                return False
            here.insert(to, here.pop(at))
        elif action == TO_BAR and here is more and len(bar) < BAR_MAX:
            bar.append(more.pop(at))
        elif action == TO_MORE and here is bar and any(k in shown for k in bar if k != key):  # never an empty row
            more.insert(0, bar.pop(at))
        else:
            return False
        changed = True
        user.nav_layout = {"bar": bar, "more": more}
    if changed:
        user.save(update_fields=["nav_layout"])
    return changed


def _matches(pages, full: str, namespace: str = "") -> bool:
    """``full`` ("ns:name") is one of ``pages``, or begins as one of them ending in "*" ("sources:*", "mfa_*")."""
    return full in pages or any(p.endswith("*") and full.startswith(p[:-1]) for p in pages)


def _full_name(path: str):
    try:
        match = resolve(path)
    except Resolver404:
        return None
    return (f"{match.namespace}:{match.url_name}" if match.namespace else match.url_name, match.namespace)


def locate(path: str):
    """(place, tab) of a page; (None, None) for others (account, entry)."""
    try:
        match = resolve(path)
    except Resolver404:
        return None, None
    full = f"{match.namespace}:{match.url_name}" if match.namespace else match.url_name
    if full in ENTRY_PAGES:
        return "entry", None
    for place in PLACES:  # a place's own pages first: the messages before the tab "My shares" (sharing:*)
        if _matches(place.pages, full):
            return place, None
    for place in PLACES:
        for tab in place.tabs:
            if _matches(tab.pages, full, match.namespace):
                return place, tab
    return None, None


def title_of(path: str) -> str:
    """The name of a page as the menu calls it, e.g. "Meine Daten › Schlaf" (for the administration's reports)."""
    place, tab = locate(path)
    if place == "entry":
        return str(_("Enter"))
    if place is None:
        return ""
    names = [str(place.label)]
    if tab is not None:
        full = _full_name(path)
        sub = next((s[0] for s in tab.subs if full and _matches(s[2], *full)), None)
        if str(tab.label) != names[0]:
            names.append(str(tab.label))
        if sub is not None and str(sub) not in names:
            names.append(str(sub))
    return " › ".join(names)


def context(request) -> dict:
    """For base.html: the places, the tabs of the current place, the crisis
    link (ADR-0059)."""
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {}
    if user.accompanies or user.is_staff or user.is_superuser:  # their own navigation (ADR-0157, ADR-0152)
        here, _tab = locate(request.path_info)
        return (
            {"nav_settings": settings_bar(user, request.path_info)}
            if here is not None and here != "entry" and here.key == "settings"
            else {}
        )
    from .service import active

    on = active(user)
    simple = getattr(user, "view_mode", "full") == "simple"
    from .service import packages_on

    packages = packages_on(user)
    place, tab = locate(request.path_info)
    entry = place == "entry"
    place = None if entry else place

    def visible(t):
        if t.key == "received":  # only for someone who has people sharing with them (request, 2026-12-07
            return receives()
        if t.show is not None:
            return t.show(on, packages)
        if t.subs:
            return bool(shown_subs(t))
        return (not t.modules or set(t.modules) & on) and not (t.advanced and simple)

    def shown_subs(t):
        return [s for s in t.subs if (not s[3] or set(s[3]) & on) and not (s[4] and simple)]

    full = _full_name(request.path_info)
    received = []

    def receives() -> bool:
        if not received:
            from sharing.models import Share

            received.append(Share.objects.filter(grantee_id=user.subject_id, revoked_at__isnull=True).exists())
        return received[0]

    def entry_of(p):
        """Where a place leads: its own page, or its first tab shown; None hides a place with nothing to show
        (ADR-0119: "Insights" in the simple view without self-experiments)."""
        if p.key == "themes" or not p.tabs:
            return reverse(p.url)
        shown = [t for t in p.tabs if visible(t)]
        if not shown:
            return None
        if any(t.url == p.url and not t.subs for t in shown) or any(
            t.subs and shown_subs(t) and shown_subs(t)[0][1] == p.url for t in shown
        ):
            return reverse(p.url)
        first = shown[0]
        return reverse(shown_subs(first)[0][1]) if first.subs else reverse(first.url)

    places = []
    for p in PLACES:
        url = entry_of(p)
        if url is not None:
            places.append(
                {
                    "key": p.key,
                    "label": p.label,
                    "short": p.short or p.label,
                    "icon": p.icon,
                    "url": url,
                    "active": place is p,
                    "where": p.where,
                    "launch": p.launch,
                }
            )
    tabs, subs = [], []
    if place is not None:
        for t in place.tabs:
            if not visible(t):
                continue
            url = reverse(shown_subs(t)[0][1]) if t.subs else reverse(t.url)
            tabs.append({"key": t.key, "label": t.label, "icon": t.icon, "url": url, "active": tab is t})
        if tab is not None and not any(t["active"] for t in tabs) and full:
            # the page's own tab is hidden (cycle and menopause share a page)
            for t, shown in zip([t for t in place.tabs if visible(t)], tabs):
                if _matches(t.pages, *full):
                    shown["active"] = True
                    break
        if place.key == "themes" and tab is None:
            tabs = []  # the choice of topics lists them already
        if tab is not None and len(shown_subs(tab)) > 1:
            subs = [
                {"label": s[0], "url": reverse(s[1]), "active": bool(full) and _matches(s[2], *full)}
                for s in shown_subs(tab)
            ]
    switch = None
    if place is not None and place.key == "themes" and len(tabs) > TOPIC_TABS:
        # Many topics (request, 2026-12-07: "too many tabs"): the current one and a list to switch; the crisis plan apart
        crisis = [t for t in tabs if t["key"] == "crisis"]
        topics = [t for t in tabs if t["key"] != "crisis"]
        switch = {
            "current": next((t for t in topics if t["active"]), None),
            "topics": topics,
            "crisis": crisis[0] if crisis else None,
        }
        tabs = []
    by_key = {p["key"]: p for p in places}
    # the person's own order (ADR-0178); a place with nothing to show keeps its position and is left out
    bar, more = layout(user)
    row = [by_key[k] for k in bar if k in by_key]
    # "More" (ADR-0167, E2/E3): the same on the phone and the desktop; on the desktop without what the row holds
    areas = [{**p, "in_row": True} for p in row[PHONE_BAR:]] + [
        {**by_key[k], "in_row": False} for k in more if k in by_key
    ]
    here = by_key.get(place.key) if place is not None else None
    in_more = bool(here and (here["where"] == "settings" or here["key"] in more))
    phone = row[:PHONE_BAR]
    return {
        "nav_topic_switch": switch,
        "nav_places": row,
        # the phone's bar: "Enter" in the middle, after the second place
        "nav_phone": [*phone[:2], {"entry": True}, *phone[2:]],
        "nav_more": {"areas": areas, "settings": by_key.get("settings")},
        # "More" is marked when the page belongs to a place in it (on the phone also the row's later places)
        "nav_more_active": in_more or bool(here and here in row[PHONE_BAR:]),
        "nav_more_active_desktop": in_more,
        "nav_header": by_key.get("messages"),
        "nav_assistant_in_row": "assistant" in bar,
        "nav_help": help_for(place, tab if place is not None else None, entry),
        "nav_settings": settings_bar(user, request.path_info)
        if place is not None and place.key == "settings"
        else None,
        "nav_tabs": tabs if len(tabs) > 1 else [],
        "nav_subs": subs,
        "nav_entry": entry,
        "nav_crisis": crisis_in_header(user, on),
        "modules_on": on,
    }


def settings_bar(user, path: str = "") -> list[dict]:
    """The bar of the settings (ADR-0167, E10): groups of links; the page marks itself (``aria-current``) by its
    address. Also for the app's pages under the settings (modules, data sources, offline)."""
    staff = user.is_staff or user.is_superuser
    groups = [
        (
            _("Personal"),
            [
                (_("Profile"), "personal_settings"),
                (_("Form of address"), "address_choice"),
                *([] if staff else [(_("Notifications"), "notification_settings")]),
            ],
        ),
    ]
    if not staff and not user.accompanies:
        from core.brand import name

        groups.append(
            (
                _("Set up %(brand)s") % {"brand": name()},
                [
                    (_("Modules and packages"), "modules:index"),
                    (_("Menu"), "modules:menu"),
                    (_("Data sources"), "sources:index"),
                    (_("Use offline"), "offline_setup"),
                    (_("Assistant"), "assistant:settings"),
                ],
            )
        )
    if getattr(user, "is_professional", False):
        groups.append(
            (
                _("Practice"),
                [
                    (_("Practice and team"), "practice"),
                    *([(_("Topics to recommend"), "care:packages")] if user.accompanying_approved else []),
                ],
            )
        )
    groups.append(
        (
            _("Security"),
            [
                (_("Email"), "account_email"),
                (_("Password"), "account_change_password"),
                (_("Two-factor authentication"), "mfa_index"),
                (_("Signed-in devices"), "usersessions_list"),
                *(
                    []
                    if staff or getattr(user, "is_professional", False) or user.accompanies
                    else [(_("This device"), "this_device")]
                ),
                (_("My security log"), "security_log"),
            ],
        )
    )
    if not staff:
        groups.append(
            (
                _("Download or delete your data"),
                [(_("Download your data"), "export_data"), (_("Delete your account"), "delete_account")],
            )
        )

    def here(url: str) -> bool:  # the bar's own page, or one below it (a data source's page under "Data sources")
        return path == url or (url != reverse("personal_settings") and path.startswith(url))

    return [
        {
            "title": title,
            "links": [{"label": label, "url": (u := reverse(name)), "active": here(u)} for label, name in links],
        }
        for title, links in groups
    ]


# Modules that point to times of crisis; the diary or questionnaires alone do
# not (everybody keeps a diary, questionnaires are in women's health too).
CRISIS_SIGNS = frozenset({"skills", "activities", "early"})


def crisis_in_header(user, on) -> bool:
    """The crisis link stays in the header only for people for whom it is
    likely to matter: the crisis plan is on and either a module of the
    depression or tension packages is on, or the person wrote a crisis plan.
    Otherwise the plan is found under "Help" (request, 2026-12-04."""
    if "crisis" not in on:
        return False
    if CRISIS_SIGNS & on:
        return True
    from mind.models import MindSettings

    return MindSettings.objects.filter(subject_id=user.subject_id).exclude(crisis={}).exists()


def describe() -> dict:
    """The map of kindly in words, for the assistant (ADR-0181, core.contributions.kindly_map): every place with its
    address, its tabs and the help of its pages, the settings, and the topics a person can switch on. The same for
    everybody: what a person has switched on is said elsewhere (assistant/abilities.py)."""
    from types import SimpleNamespace

    from core.brand import name
    from core.modules import PACKAGES

    from .help import HELP

    def helped(key: str) -> str:
        return (" " + str(HELP[key]).replace("%(brand)s", name())) if key in HELP else ""

    lines = [f"- {_('Enter')} ({reverse('entry')}):{helped('entry')}"]
    for place in PLACES:
        if place.where == "settings":
            continue
        lines.append(f"- {place.label} ({reverse(place.url)}):{helped(place.key)}")
        if place.key == "themes":
            continue  # one tab per topic: the topics are listed on their own
        for tab in place.tabs:
            subs = ", ".join(str(sub[0]) for sub in tab.subs)
            lines.append(
                f"  - {tab.label} ({reverse(tab.subs[0][1] if tab.subs else tab.url)})"
                + (f" [{subs}]" if subs else "")
                + (":" + helped(f"{place.key}.{tab.key}") if f"{place.key}.{tab.key}" in HELP else "")
            )
    person = SimpleNamespace(is_staff=False, is_superuser=False, accompanies=False, is_professional=False)
    lines.append(f"- {_('Settings')} ({reverse('personal_settings')}):{helped('settings')}")
    for group in settings_bar(person):
        lines.append(
            f"  - {group['title']}: " + ", ".join(f"{link['label']} ({link['url']})" for link in group["links"])
        )
    topics = [(p.key, str(p.name), str(p.description), tuple(p.modules)) for p in PACKAGES.values()]
    return {"places": lines, "topics": topics}
