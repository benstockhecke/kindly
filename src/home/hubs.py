"""
Places of the navigation that are pages of their own (ADR-0059):
"+ Enter" (everything one can note, as large tiles), "Help" (the tools of
the modules) and "People" (contacts, shares, notes for the next session).
Each tile shows only when its module is on.
"""

from __future__ import annotations

from dataclasses import dataclass

from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from core import spa
from core.rls import ensure_subject
from modules.registry import PACKAGES
from modules.service import active


def _tiles(items, on) -> list[dict]:
    return [
        {"title": t, "text": d, "icon": i, "url": u() if callable(u) else reverse(u)}
        for t, d, i, u, needs in items
        if not needs or set(needs) & on
    ]


# --- "+ Enter" (ADR-0059, ADR-0166): fixed groups, a fixed order, "Recent" on top, today's status ---------------

# The groups in their order (E1); a new module puts its tile into one of them, a new group needs an ADR.
GROUPS = (
    ("feel", _("How you are")),
    ("measure", _("Measure")),
    ("care", _("Treatment and everyday life")),
    ("phase", _("Stage of life")),
    ("file", _("File and plan")),
    ("upload", _("From a device or an app")),
)
GROUPED_FROM = 9  # up to 8 tiles: one list without headings (E1)
RECENT_DAYS, RECENT_MOST, RECENT_FROM = 14, 4, 2  # "Recent" (E2)


@dataclass(frozen=True)
class Entry:
    group: str
    key: str  # what it is; the two tiles for blood pressure share it (only one of them shows)
    title: object
    text: object
    icon: str
    url: object  # a URL name or a function giving the address
    needs: tuple = ()  # one of these modules on; empty: for everyone
    daily: bool = False  # a routine of the day: its tile shows "today ✓ 07:40" (E3)


ENTRIES = (
    Entry(
        "feel", "diary", _("How I feel"), _("Mood, energy, feelings, a note"), "smile", "mind:diary", ("diary",), True
    ),
    Entry(
        "feel",
        "pain",
        _("Pain"),
        _("How strong, how much it got in the way"),
        "bandage",
        lambda: reverse("mind:diary") + "#now-pain.now",
        ("pain",),
    ),
    Entry(
        "feel",
        "stress",
        _("Stress"),
        _("How stressed, and from what"),
        "wind",
        lambda: reverse("mind:stress") + "#checkin",
        ("stress",),
    ),
    Entry(
        "feel",
        "illness",
        _("Acute complaints"),
        _("Symptoms and temperature"),
        "thermometer",
        "illness:index",
        ("illness",),
    ),
    Entry(
        "feel",
        "questionnaire",
        _("Questionnaire"),
        _("PHQ-9, GAD-7 and others"),
        "clipboard-list",
        "questionnaires:index",
        ("questionnaires",),
    ),
    Entry(
        "measure",
        "blood_pressure",
        _("Blood pressure"),
        _("Systolic, diastolic, pulse"),
        "heart-pulse",
        lambda: reverse("health:own") + "?open=vitals#area-vitals",
        daily=True,
    ),
    Entry(
        "measure",
        "blood_pressure",
        _("Blood pressure"),
        _("Morning or evening, two readings"),
        "heart-pulse",
        lambda: reverse("selfcare:pressure") + "#measure",
        ("bloodpressure",),
        True,
    ),
    Entry(
        "measure",
        "body",
        _("Weight and body"),
        _("Weight, body fat, waist"),
        "scale",
        lambda: reverse("health:own") + "?open=body#area-body",
    ),
    Entry(
        "measure",
        "lab",
        _("Laboratory report"),
        _("Values by hand or from a report"),
        "test-tube",
        "health:lab_new",
        ("lab",),
    ),
    Entry("measure", "value", _("Any other value"), _("Everything you measured yourself"), "activity", "health:own"),
    Entry(
        "care",
        "meds",
        _("Medication taken"),
        _("Tick off, as needed, side effects"),
        "pill",
        lambda: reverse("meds:index") + "#today",
        ("meds",),
        True,
    ),
    Entry(
        "care",
        "sleep_diary",
        _("Sleep diary"),
        _("Last night: bed, awake, up"),
        "moon",
        lambda: reverse("selfcare:sleep") + "#night",
        ("sleepcare",),
        True,
    ),
    Entry(
        "phase",
        "cycle",
        _("Period and cycle"),
        _("Bleeding, symptoms, temperature"),
        "droplet",
        lambda: reverse("women:index") + "#day",
        ("cycle",),
        True,
    ),
    Entry(
        "phase",
        "menopause",
        _("Hot flushes"),
        _("Hot flushes, night sweats"),
        "thermometer-sun",
        lambda: reverse("women:menopause") + "#day",
        ("menopause",),
        True,
    ),
    Entry(
        "phase",
        "men",
        _("Men's health"),
        _("At night, bladder, energy"),
        "mars",
        lambda: reverse("selfcare:men") + "#day",
        ("men",),
        True,
    ),
    Entry("file", "document", _("Document"), _("Finding, letter, report"), "file-text", "documents:index"),
    Entry("file", "appointment", _("Appointment"), _("Into the calendar"), "calendar", "planner:week"),
)


def _url(url) -> str:
    return url() if callable(url) else reverse(url)


def entries_for(on: set) -> list[Entry]:
    """The entries of the modules switched on, in their fixed order; blood pressure once (ADR-0068)."""
    shown = [e for e in ENTRIES if not e.needs or set(e.needs) & on]
    if "bloodpressure" in on:  # the measuring page instead of the general form
        shown = [e for e in shown if not (e.key == "blood_pressure" and not e.needs)]
    return shown


def file_sources(on: set, switched_on: set) -> list:
    """The file sources the person switched on (request, 2026-12-12/13): switched on means wanted, also without its
    topic (ResMed had needed "cpap" on as well and so was missing after an import)."""
    from sources import registry
    from sources.adapters import FileSource

    return [
        a
        for a in registry.all_adapters()
        if isinstance(a, FileSource) and getattr(a, "listed", True) and a.source in switched_on
    ]


def entry_hub(user, now=None) -> dict:
    """ "+ Enter" for the API (home/api.py): the groups with their tiles, "Recent" and today's status (ADR-0166)."""
    from . import usage

    on = active(user)
    entries = entries_for(on)
    from sources.models import SourceConnection

    switched_on = {
        source
        for source, options in SourceConnection.objects.filter(subject_id=user.subject_id).values_list(
            "source", "options"
        )
        if not (options or {}).get("entry_off")  # switched off on the page of the sources, data kept
    }
    sources = file_sources(on, switched_on)
    used = usage.entry_usage(user.subject_id, now)
    imported = usage.last_imports(user.subject_id, [a.source for a in sources])

    def tile(e: Entry) -> dict:
        found = used.get(e.key, {})
        return {
            "key": e.key,
            "title": str(e.title),
            "text": str(e.text),
            "icon": e.icon,
            "href": _url(e.url),
            "today": found.get("today") if e.daily else None,
            "done": found.get("done") if e.daily else None,
            "due": found.get("due") if e.daily else None,
            "last": None,
        }

    tiles = [tile(e) for e in entries]
    uploads = [
        {
            "key": f"upload:{a.source}",
            "title": str(getattr(a, "short_label", "") or a.label),
            "text": str(a.summary),
            "icon": a.icon,
            "href": reverse("sources:upload", args=[a.source]),
            "today": None,
            "done": None,
            "due": None,
            "last": imported.get(a.source),
        }
        for a in sources
    ]
    groups = []
    for key, title in GROUPS:
        members = uploads if key == "upload" else [t for t, e in zip(tiles, entries, strict=True) if e.group == key]
        if members:
            groups.append({"key": key, "title": str(title), "tiles": members})
    count = len(tiles) + len(uploads)
    ranked = sorted(
        (t for t in tiles if used.get(t["key"], {}).get("count")),
        key=lambda t: (-used[t["key"]]["count"], -used[t["key"]]["latest"]),
    )
    recent = ranked[:RECENT_MOST] if count >= GROUPED_FROM and len(ranked) >= RECENT_FROM else []
    return {"grouped": count >= GROUPED_FROM, "groups": groups, "recent": recent}


# "+ Enter" is a page of the app (ADR-0162; frontend/src/features/hubs); its tiles come from home/api.py
entry = spa.shell("entry", _("Enter"))


@login_required
def help_page(request):
    """The former place "Help": its tools are in the topics now (ADR-0067)."""
    return redirect("themes")


@login_required
def themes(request):
    """My topics: one topic leads straight to its page, several to a choice."""
    from modules.themes import mine

    ensure_subject(request.user.subject_id)
    on = active(request.user)
    from modules.service import packages_on

    found = mine(on, packages_on(request.user))
    if len(found) == 1:
        return redirect(found[0].url_name)
    return _TOPICS(request)  # the choice is a page of the app; its tiles come from home/api.py


def theme_tiles(user) -> list[dict]:
    """The person's topics, a tile each; for the API."""
    from modules.service import packages_on
    from modules.themes import mine

    return [
        {"title": t.title, "text": PACKAGES[t.key].for_whom, "icon": t.icon, "url": reverse(t.url_name)}
        for t in mine(active(user), packages_on(user))
    ]


_TOPICS = spa.shell("themes", _("My topics"))
themes.spa_frame = "themes"  # type: ignore[attr-defined]  # an address of the app (core.spa.routes)


def _theme(user, key):
    """(the topic, where to go instead): the topic when it is one of the person's; (None, None) when there is no
    such topic page."""
    from modules.service import packages_on
    from modules.themes import BY_KEY

    item = BY_KEY.get(key)
    if item is None or item.page:
        return None, None
    if not item.shown(active(user), packages_on(user)):
        return None, "themes"
    return item, None


def theme_data(user, key: str) -> dict | None:
    """The page of one topic for the API. request, 2026-12-07: one comes here when the topic is on one's mind; so
    first how one is now, then where one stands, what one has done, and concrete help. None when the topic is
    not the person's."""
    from django.utils import formats, timezone

    from goals.presets import offered
    from health import journal
    from health.units import shown_unit
    from health.views import fmt
    from modules.themes import how_you_are

    item, _elsewhere = _theme(user, key)
    if item is None:
        return None
    subject_id = user.subject_id
    on = active(user)
    today = timezone.localdate()
    entry = None
    if item.entry:
        label, name, anchor = item.entry
        entry = {"label": str(label), "href": reverse(name) + anchor}
    checkin = []
    if item.entry and item.entry[1] == "mind:diary" and "diary" in on:
        from mind.anchors import describe
        from mind.topics import MOMENT
        from mind.views import scales

        checkin = [
            {
                "key": found["q"].key,
                "text": str(found["q"].text),
                "low": str(found["q"].low),
                "high": str(found["q"].high),
                "examples": describe(found["q"].key)["examples"],
            }
            for found in scales(MOMENT, subject_id=subject_id)
        ]
    good_today = None
    if key == "fitness" and "training" in on:  # Zielgruppen Z4: what could do you good today
        from health.readiness import options

        g = options(subject_id, today)
        good_today = {
            "feel": g["feel"],
            "feelings": [{"value": value, "label": str(label)} for value, label in g["feelings"]],
            "options": [{"title": str(o["title"]), "text": str(o["text"])} for o in g["options"]],
            "reasons": " ".join(str(r) for r in [*g["rest"], *g["move"]]),
            "differs": g["differs"],
        }
    numbers = []
    for r in how_you_are(subject_id, item.numbers, today):
        concept, spark = r["concept"], r["spark"] or {}
        unit = shown_unit(concept.unit, concept.code)
        before = ""
        if r["before"] is not None:
            arrow = "↑" if r["now"] > r["before"] else ("↓" if r["now"] < r["before"] else "→")
            before = f"{arrow} " + _("four weeks before: %(v)s") % {"v": fmt(float(r["before"]), concept)}
        numbers.append(
            {
                "name": str(concept.name),
                "href": reverse("health:concept", args=[r["code"]]),
                "value": fmt(float(r["now"]), concept) + (f" {unit}" if unit else ""),
                "before": before,
                "line": spark.get("line") or "",
                "dots": [[float(x), float(y)] for x, y in spark.get("dots") or []],
            }
        )
    recent = [row for _day, rows in journal.entries(subject_id, today)["days"] for row in rows][:5]
    tools = [
        t
        for t in _tiles(item.tools, on)
        if not t["url"].startswith((reverse("questionnaires:index"), reverse("visit:report")))
    ]
    return {
        "title": str(item.title),
        "checkin": checkin,
        "diary": reverse("mind:diary"),
        "entry": entry,
        "good_today": good_today,
        "has_numbers": bool(item.numbers),
        "numbers": numbers,
        "recent": [
            {"icon": r["icon"], "day": formats.date_format(r["day"], "D j.n."), "text": str(r["text"])} for r in recent
        ],
        "tools": [
            {"title": str(t["title"]), "text": str(t["text"]), "icon": t["icon"], "href": t["url"]} for t in tools
        ],
        "presets": [
            {"label": str(p.title), "href": f"{reverse('goals:experiments')}?preset={p.key}"}
            for p in offered(on)
            if set(p.modules) & set(item.modules)
        ],
    }


_THEME = spa.shell("theme", _("My topics"))


@login_required
def theme(request, key):
    """The page of one topic is a page of the app (ADR-0162)."""
    from django.http import Http404

    item, elsewhere = _theme(request.user, key)
    if elsewhere:
        return redirect(elsewhere)
    if item is None:
        raise Http404
    ensure_subject(request.user.subject_id)
    return _THEME(request)


theme.spa_frame = "theme"  # type: ignore[attr-defined]  # an address of the app (core.spa.routes) ...
theme.spa_route = "/topics/$key/"  # type: ignore[attr-defined]  # ... one for all topics, each with its fixed address


def people_overview(user) -> dict:
    """A short overview of what happened lately (request, 2026-12-07: who looked at shared data, the active shares,
    the contacts changed last, and the notes for the next session. For the API (home/api.py)."""
    from django.db.models import Max
    from django.utils import timezone

    from contacts.models import Contact
    from health.domains import DOMAINS, SHORT
    from sharing.models import Share, ShareAccess
    from sharing.notes import listed
    from sharing.views import _people, note_targets, shown_name

    ensure_subject(user.subject_id)
    now = timezone.now()
    mine = [s for s in Share.objects.filter(subject_id=user.subject_id).order_by("-created_at") if s.is_active(now)]
    received = [s for s in Share.objects.filter(grantee_id=user.subject_id) if s.is_active(now)]
    accounts = _people([s.grantee_id for s in mine])

    def who(share):
        account = accounts.get(share.grantee_id)
        return shown_name(account) if account else share.label

    by_id = {s.pk: s for s in mine}
    last = dict(
        ShareAccess.objects.filter(share__in=list(by_id))
        .values("share_id")
        .annotate(at=Max("viewed_at"))
        .values_list("share_id", "at")
    )
    accesses = sorted(
        ({"who": who(by_id[k]), "at": at} for k, at in last.items()), key=lambda a: a["at"], reverse=True
    )[:5]
    shares = [
        {
            "who": who(s),
            "role": s.get_role_display(),
            "until": s.valid_until,
            "areas": [SHORT.get(d, DOMAINS.get(d, d)) for d in s.domains],
        }
        for s in mine[:5]
    ]
    contacts = list(Contact.objects.filter(subject_id=user.subject_id).order_by("-updated_at")[:5])
    targets = note_targets(user)
    return {
        "accesses": accesses,
        "shares": shares,
        "shares_more": max(0, len(mine) - 5),
        "contacts": contacts,
        "contacts_total": Contact.objects.filter(subject_id=user.subject_id).count(),
        "received": len(received),
        "proxy": sum(1 for s in received if "proxy" in (s.items or [])),
        "note_targets": targets,
        "my_notes": listed([s.pk for s, _n in targets], limit=5) if targets else [],
    }


# "People" is a page of the app (ADR-0162; frontend/src/features/people); its data come from home/api.py
people = spa.shell("people", _("People"))


def folder(request):
    """The health folder went into "Help" and "History" (ADR-0059), "Help"
    into "My topics" (ADR-0067)."""
    return redirect("themes")
