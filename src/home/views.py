"""
The start page (ADR-0024): widgets on a grid the person arranges.

The page is rendered here with every widget's content; the browser only
places the widgets on the grid, lets the person move and resize them in
edit mode and draws the charts (static/js/home.js). Changes of place and
size are stored at once (JSON); adding a widget or changing its settings
reloads the page.
"""

from __future__ import annotations

import json
from datetime import datetime, time, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Max
from django.http import Http404, HttpResponseBadRequest, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import formats, timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_POST

from core import contributions
from core.numbers import Ambiguous
from core.rls import ensure_subject
from planner.external import calendar_choices, connected_sources

from . import glance, tasks_widget
from . import widgets as W
from .models import HomeLayout


def _choices(subject_id) -> dict:
    from analysis import data
    from analysis.models import Board
    from health.models import catalogue

    concepts = catalogue()
    from core.rls import distinct_of

    with_data = set(distinct_of("observation", "concept", subject_id))  # DA-09: not every row
    features = data.stored_features(subject_id) & set(data.feature_catalogue())
    boards = {
        b.pk: [c["id"] for c in (b.config or {}).get("charts", [])] for b in Board.objects.filter(subject_id=subject_id)
    }
    quantities = {c for c in with_data if c in concepts and concepts[c].kind == "quantity"}
    from analysis.models import AnalysisRun

    runs = list(
        AnalysisRun.objects.filter(subject_id=subject_id, status=AnalysisRun.Status.DONE)
        .exclude(requested_by=AnalysisRun.Requester.AUTO)
        .order_by("-created_at")
        .values_list("pk", flat=True)[:30]
    )
    from analysis.recipes import NORMAL_VALUES
    from health.own import enterable

    entries = [c.code for items in enterable(concepts).values() for c in items]
    from mind.topics import MOMENT, SCALE
    from mind.views import _questions

    scales = [(q.key, str(q.label or q.text)) for q in _questions(subject_id, MOMENT, {SCALE})]
    return {
        "concepts": quantities,
        "features": features,
        "boards": boards,
        "runs": runs,
        "entries": entries,
        "scales": [k for k, _l in scales],
        "scale_names": dict(scales),
        "normal": [c for c, _log, _worse in NORMAL_VALUES if c in features],
        "default_values": [c for c in W.KEY_VALUES if c in quantities] or sorted(quantities),
        "default_chart": ["obs:loinc:93832-4", "obs:loinc:41950-7", "obs:loinc:40443-4"],
        # each calendar by itself, and the connections as before (a choice stored before 2026-12-18 stays)
        "calendars": [*calendar_choices(subject_id), *connected_sources(subject_id)],
        "task_places": [key for key, _name in tasks_widget.places(subject_id)],
    }


def _layout(subject_id, choices, pro: bool = False, user=None) -> HomeLayout:
    layout = HomeLayout.objects.filter(subject_id=subject_id).first()
    if layout is None:
        layout = HomeLayout.objects.create(
            subject_id=subject_id, widgets=W.pro_defaults(choices, user) if pro else W.defaults(choices)
        )
    elif pro and W.is_old_pro_default(layout.widgets):
        # never changed: the start page of the role (ADR-0157); who arranged their page keeps it
        layout.widgets = W.pro_defaults(choices, user)
        layout.save(update_fields=["widgets", "updated_at"])
    return layout


def _pro_choices(user) -> dict:
    """What a professional's widgets may point to: the active shares to them."""
    from sharing.models import Share

    now = timezone.now()
    return {"shares": [s.pk for s in Share.objects.filter(grantee_id=user.subject_id) if s.is_active(now)]}


def _setup(request):
    """(choices, kinds, professional?) of the signed-in account."""
    user = request.user
    if user.accompanies:
        return _pro_choices(user), W.pro_kinds(user=user), True
    return _choices(user.subject_id), W.KINDS, False


# --- What each widget shows -----------------------------------------------------------------------


def _normal(ctx) -> dict:
    """{concept code: the item of the daily normal ranges} (ADR-0028, ADR-0071)."""
    if "normal" not in ctx:
        from analysis import present

        run, _updating = _daily_analyses(ctx)["normal_ranges"]
        status = present.normal_status(run, ctx["features"]) or {"items": []}
        ctx["normal"] = {i["code"].removeprefix("obs:"): i for i in status["items"]}
    return ctx["normal"]


def _value(widget, ctx):
    """One value, rated as on every other page (health.assess, ADR-0071)."""
    from health import assess
    from health.views import chart_units, short_name

    code = widget["s"].get("code")
    concept = ctx["concepts"].get(code)
    days = ctx["daily"].get(code) if code else None
    if not concept or not days:
        return {"empty": True}
    normal = _normal(ctx).get(code)
    found = assess.assess(
        concept,
        days,
        normal["latest"] if normal else None,
        timezone.localdate(),
        assess.rated(code, ctx["subject_id"]),
    )
    since = timezone.localdate() - timedelta(days=widget["s"]["days"])
    series = [
        [d.isoformat(), round(v, concept.decimals + 1)]
        for d, (v, _s) in sorted(days.items())
        if d >= since and not (found["so_far"] and d == timezone.localdate())
    ]
    from health.units import shown_unit
    from health.views import fmt

    band = found.get("band")
    usual = ""
    if band:  # "6 h 40 min – 7 h 30 min" or "52–58 /min": the range in numbers under the curve
        unit = shown_unit(concept.unit, concept.code)
        if concept.unit == "h":  # hours as "6:29–7:08 h": short enough for one line in a narrow card
            low, high = (f"{round(v * 60) // 60}:{round(v * 60) % 60:02d}" for v in band)
            usual = f"{low}–{high} h"
        else:
            places = found.get("places")  # 38 ms "above 34–38" would read as inside: one decimal more
            low, high = fmt(band[0], concept, places), fmt(band[1], concept, places)
            usual = f"{low}–{high} {unit}".strip() if unit else f"{low} – {high}"
    return {
        "concept": concept,
        "short": short_name(concept),
        "a": found,
        "aria": assess.sentence(concept, found),
        "usual": usual,
        "href": reverse("health:concept", args=[code]),
        "data": {
            **chart_units(concept),
            "decimals": concept.decimals,
            "days": widget["s"]["days"],
            "band": found["band"],
            "series": series,
        },
    }


def _chart(widget, ctx):
    """Any kind of chart over the last days, as on a tab (ADR-0025, ADR-0026)."""
    from analysis import boards

    s = widget["s"]
    kind, codes = s.get("kind", "line"), s["codes"]
    if not codes or (kind == "scatter" and len(codes) < 2):
        return {"empty": True, "two": kind == "scatter"}
    value = (lambda c: {"f": c, "t": "avg", "w": s["smooth"]}) if s["smooth"] > 1 else (lambda c: {"f": c, "t": "none"})
    chart = {"id": "c1", "type": kind, "values": [value(c) for c in codes], "filter": "all"}
    if kind == "line":
        chart.update(
            mark="line", scale="own", ma=s.get("ma", []), trend=s.get("trend", False), curve=s.get("curve", False)
        )
    elif kind == "scatter":
        chart.update(x=value(codes[0]), values=[value(codes[1])], lag=s.get("lag", 0))
    elif kind in ("box", "table"):
        chart.update(group=s.get("group", "weekday"), sums=s.get("sums", False))
    config = boards.clean({"periods": [{"preset": str(s["days"])}], "charts": [chart]}, ctx["choices"]["features"])
    if not config["charts"]:
        return {"empty": True}
    result = ctx["compute"](config)
    shown = result["charts"]["c1"]
    if kind == "scatter":
        title = shown["y"]["name"] + " ↔ " + shown["x"]["name"]
    elif kind in ("pattern", "calendar"):
        title = shown["value"]["name"]
    else:
        title = " · ".join(v["name"] for v in shown["values"])
    return {"data": {"chart": shown, "periods": result["periods"], "kind": kind}, "title": title}


def _board_chart(widget, ctx):
    from analysis import boards
    from analysis.models import Board

    s = widget["s"]
    board = Board.objects.filter(pk=s.get("board"), subject_id=ctx["subject_id"]).first()
    if board is None or not s.get("chart"):
        return {"empty": True}
    config = boards.clean(board.config, ctx["choices"]["features"])
    charts = [c for c in config["charts"] if c["id"] == s["chart"]]
    if not charts:
        return {"empty": True}
    result = ctx["compute"]({"periods": config["periods"], "charts": charts})
    shown = result["charts"][charts[0]["id"]]
    title = charts[0]["title"] or " · ".join(v["name"] for v in shown.get("values", [])) or board.name
    return {
        "data": {"chart": shown, "periods": result["periods"], "kind": shown["type"]},
        "title": title,
        "board": board.name,
        "href": reverse("analysis:board", args=[board.pk]),
    }


def _discovery(ctx):
    if "discovery" not in ctx:
        from analysis import present
        from analysis.views import daily_discovery

        current, updating = daily_discovery(ctx["subject_id"])  # also keeps it up to date (once a day)
        page = present.discovery_of(current, ctx["features"]) if current and current.result else None
        ctx["discovery"] = (current, updating, page)
    return ctx["discovery"]


def _connections(widget, ctx):
    from analysis import present

    current, updating, page = _discovery(ctx)
    rows = present.highlights(page, widget["s"]["count"], therapy=False) if page else []
    return {"rows": rows, "updating": updating, "none": current is not None and not rows}


def _patterns(widget, ctx):
    from analysis import present

    current, updating, _page = _discovery(ctx)
    cards = (
        present.pattern_cards(
            current.result.get("patterns", []), ctx["features"], twins=present.twin_groups(current.result)
        )
        if current and current.result
        else []
    )
    for card in cards:
        card["explore"] = reverse("analysis:explore") + "?pattern=" + card["code"]
    return {"cards": cards[: widget["s"]["count"]], "updating": updating}


def _daily_analyses(ctx):
    if "daily_analyses" not in ctx:
        from analysis.views import daily

        ctx["daily_analyses"] = daily(ctx["subject_id"])  # also keeps them up to date (once a day)
    return ctx["daily_analyses"]


def _trends(widget, ctx):
    from analysis import present
    from analysis.views import striking_size, watched_trend_cards

    s = widget["s"]
    if s["source"] == "mine":
        return {"cards": watched_trend_cards(ctx["subject_id"], ctx["features"])[: s["count"]], "mine": True}
    run, updating = _daily_analyses(ctx)["trends"]
    cards = (
        present.trend_cards(run.result, ctx["features"], striking_size(ctx["subject_id"]))["cards"]
        if run and run.result
        else []
    )
    return {"cards": cards[: s["count"]], "updating": updating, "none": run is not None and not cards}


def _hrv(widget, ctx):
    """The normal range of one value (ADR-0028; the key is still "hrv")."""
    from analysis import present

    run, updating = _daily_analyses(ctx)["normal_ranges"]
    status = present.normal_status(run, ctx["features"])
    items = (status or {}).get("items", [])
    # the chosen value; else (none chosen yet, or no range for it) the first one that needs attention, or the first
    item = (
        next((i for i in items if i["code"] == widget["s"].get("code")), None)
        or next((i for i in items if i["attention"]), None)
        or next(iter(items), None)
    )
    if item is None:
        return {"updating": updating}
    return {
        "status": {**item, "run": run},
        "together": status["together"],
        "data": {"chart": item["chart"], "periods": [], "kind": "band"},
    }


def _sleep_regularity(widget, ctx):
    from analysis import present

    run, updating = _daily_analyses(ctx)["sleep_regularity"]
    return {"status": present.sleep_status(run), "updating": updating}


def _analysis(widget, ctx):
    """The result of an analysis the person started, in short."""
    from analysis import present
    from analysis.models import AnalysisRun
    from analysis.recipes import RECIPES

    run = AnalysisRun.objects.filter(pk=widget["s"].get("run"), subject_id=ctx["subject_id"]).first()
    if run is None:
        return {"empty": True}
    result, params, features = run.result or {}, run.params or {}, ctx["features"]
    body = {
        "run": run,
        "name": RECIPES[run.recipe].name if run.recipe in RECIPES else run.recipe,
        "href": reverse("analysis:run", args=[run.pk]),
    }
    if run.recipe == "association":
        body["findings"] = [
            present.finding({**row, "x": params["x"], "y": params["y"]}, features)
            for row in result.get("lags", [])
            if "effect" in row
        ]
    elif run.recipe == "discover" and result:
        body["findings"] = present.highlights(present.discovery(result, features), 4, therapy=False)
    elif run.recipe == "compare" and result.get("difference") is not None:
        from analysis.views import _name, _unit

        body["text"] = _(
            "%(y)s after %(x)s above the threshold: %(d)s %(unit)s against the other days "
            "(adjusted for trend and weekday)."
        ) % {
            "y": _name(features, params["y"]),
            "x": _name(features, params["x"]),
            "d": present._number(result["difference"], 2),
            "unit": _unit(features, params["y"]),
        }
    elif run.recipe == "trends" and result:
        from analysis.views import striking_size

        body["cards"] = present.trend_cards(result, features, striking_size(run.subject_id))["cards"][:4]
    elif run.recipe == "hrv_baseline":
        body["text"] = (present.hrv_status(run) or {}).get("text")
    elif run.recipe == "normal_ranges":
        status = present.normal_status(run, features) or {"items": [], "together": None}
        body["text"] = status["together"] or " ".join(f"{i['name']}: {i['text']}" for i in status["items"])
    elif run.recipe == "sleep_regularity":
        body["text"] = (present.sleep_status(run) or {}).get("text")
    return body


CLAIM_SECONDS = 600


def _shares(widget, ctx):
    from django.contrib.auth import get_user_model

    from health.domains import DOMAINS
    from sharing.context import claim_shares
    from sharing.models import Share, ShareAccess

    # Shares addressed to my email are claimed at sign-in; here again at most every ten minutes, not on
    # every view of the start page (DA-10: eight queries each time).
    session = ctx["request"].session
    if timezone.now().timestamp() - session.get("kindly_claimed_at", 0) > CLAIM_SECONDS:
        claim_shares(ctx["user"])
        session["kindly_claimed_at"] = timezone.now().timestamp()
    now = timezone.now()
    mine = [s for s in Share.objects.filter(subject_id=ctx["subject_id"]).order_by("-created_at") if s.is_active(now)]
    to_me = [s for s in Share.objects.filter(grantee_id=ctx["subject_id"]).order_by("-created_at") if s.is_active(now)]
    last = dict(
        ShareAccess.objects.filter(share__in=[s.pk for s in mine])
        .values("share_id")
        .annotate(last=Max("viewed_at"))
        .values_list("share_id", "last")
    )
    emails = dict(
        get_user_model().objects.filter(subject_id__in=[s.subject_id for s in to_me]).values_list("subject_id", "email")
    )
    return {
        "mine": [
            {
                "label": s.label,
                "domains": ", ".join(str(DOMAINS.get(d, d)) for d in s.domains),
                "last": last.get(s.pk),
                "until": s.valid_until,
            }
            for s in mine
        ],
        "to_me": [{"email": emails.get(s.subject_id, "–"), "href": reverse("care:person", args=[s.pk])} for s in to_me],
    }


def _sources(widget, ctx):
    """Each source with what is actually there (ADR-0071): the newest
    measurement and the last import, from the data, not only from the
    connection's state (file uploads have no sync state)."""
    from django.db.models import Max as Newest

    from sources import registry
    from sources.models import ImportRun, RawRecord, SourceConnection, SyncState

    # A fixed number of queries, however many connections (DA-10: before, 3-4 per connection).
    subject_id = ctx["subject_id"]
    connections = list(SourceConnection.objects.filter(subject_id=subject_id).order_by("source"))
    synced = dict(
        SyncState.objects.filter(subject_id=subject_id)
        .order_by()
        .values("connection_id")
        .annotate(t=Newest("last_success_at"))
        .values_list("connection_id", "t")
    )
    runs = dict(
        ImportRun.objects.filter(subject_id=subject_id, status=ImportRun.Status.SUCCESS)
        .order_by()
        .values("connection_id")
        .annotate(t=Newest("finished_at"))
        .values_list("connection_id", "t")
    )
    measured = dict(
        RawRecord.objects.filter(subject_id=subject_id, deleted_at__isnull=True)
        .order_by()
        .values("source")
        .annotate(t=Newest("occurred_at"))
        .values_list("source", "t")
    )  # a source with records but no time: None
    rows = []
    for c in connections:
        try:
            label = registry.get(c.source).label
        except registry.UnknownSource:
            label = c.source
        imported = [t for t in (synced.get(c.pk), runs.get(c.pk)) if t]
        rows.append(
            {
                "label": label,
                "status": c.get_status_display(),
                "ok": c.status == "active",
                "imported": max(imported) if imported else None,
                "measured": measured.get(c.source),
                "has_data": c.source in measured,
                "href": reverse("sources:index"),
            }
        )
    return {"rows": rows}


def _quick_entry(widget, ctx):
    """The fields of the chosen entry (ADR-0040): weight and body fat, body
    fat from tape or caliper, a laboratory value, or any single value."""
    from health import own
    from health.models import Concept

    entry = widget["s"]["entry"]
    concepts = ctx["concepts"]
    if entry == "lab":
        labs = Concept.objects.filter(domains__contains=["lab"], kind="quantity").order_by("name_de")
        return {"entry": "lab", "labs": labs, "title": _("Laboratory value")}
    context = own.body_context(ctx["user"], timezone.localdate())
    lacking = []
    if entry == "tape":
        codes = [own.WAIST, own.NECK] + ([own.HIP] if context["formula"] != "male" else [])
        lacking = own.missing(context, "tape")
    elif entry == "caliper":
        codes = list(own.caliper_sites(context["formula"]))
        lacking = own.missing(context, "caliper")
    elif entry == "body":
        codes = ["loinc:29463-7", "loinc:41982-0"]
    elif entry == "pressure":
        codes = ["loinc:8480-6", "loinc:8462-4"]
    elif entry == "illness":  # the chosen fields; the app reads and writes the page of acute complaints (ADR-0164)
        names = W.illness_fields()
        chosen = widget["s"].get("fields") or list(W.ILLNESS_FIELDS_FIRST)
        fields = [(key, names[key], "°C" if key == "temperature" else "") for key in chosen if key in names]
        return {"entry": "illness", "fields": fields, "missing": [], "title": _("Acute complaints")}
    else:
        codes = [entry]
    from health.units import label as unit_label

    fields = [(code, concepts[code].name, unit_label(concepts[code].unit)) for code in codes if code in concepts]
    # the title says what is entered (request, 2026-12-07, not "Quick entry"
    from health.views import short_name

    titles = {
        "tape": _("Body fat (tape measure)"),
        "caliper": _("Body fat (caliper)"),
        "body": _("Weight and body fat"),
        "pressure": _("Blood pressure"),
    }
    title = titles.get(entry) or (short_name(concepts[entry]) if entry in concepts else "")
    return {"entry": entry, "fields": fields, "missing": lacking, "title": title}


def _checkin(widget, ctx):
    """One slider per widget (request, 2026-12-07, titled by what it asks."""
    from mind.topics import MOMENT
    from mind.views import scales

    key = widget["s"].get("scale")
    return {
        "scales": scales(MOMENT, subject_id=ctx["subject_id"], only=key),
        "title": ctx["choices"].get("scale_names", {}).get(key, ""),
    }


def _soreness(widget, ctx):
    from datetime import date as date_

    from health.soreness import widget as body_map

    try:  # the arrows go back to earlier days (?sore=YYYY-MM-DD)
        day = date_.fromisoformat(ctx["request"].GET.get("sore", ""))
    except ValueError:
        day = None
    return body_map(ctx["subject_id"], day)


def _today(widget, ctx):
    """Today (ADR-0047): the calendar of the day and what is due; later
    apps add their own lines (core.contributions.today_lines)."""
    from planner.today import entries_on

    day = timezone.localdate()
    lines = [line for f in contributions.today_lines for line in f(ctx["subject_id"], day)]
    lines += [
        {"title": e["title"], "time": e["start"].strftime("%H:%M") if e["start"] else "", "entry": e}
        for e in entries_on(ctx["subject_id"], day)
    ]
    # one list by time; lines without a time (all-day, a running self-experiment) first
    lines.sort(key=lambda line: (line.get("time") or "", 0 if line.get("due") else 1))
    # the entry of the day of the person's topics first (Zielgruppen Z1: the diary first, a watch optional)
    from core.modules import active, packages_on
    from modules.themes import mine

    user = ctx["request"].user if ctx.get("request") else None
    daily = (
        [{"label": t.daily[0], "url": reverse(t.daily[1])} for t in mine(active(user), packages_on(user)) if t.daily]
        if user
        else []
    )
    return {"lines": lines, "daily": daily}


def _news(widget, ctx):
    """What changed with the latest updates (ADR-0079)."""
    from .news import shown

    return {"entries": shown()}


ADVICE_TITLES = {
    "today": gettext_lazy("Recommendations for today"),
    "week": gettext_lazy("Recommendations for this week"),
    "general": gettext_lazy("Recommendations in general"),
}


def _advice(widget, ctx):
    """The newest recommendations of the assistant's morning analysis (ADR-0172), of the widget's horizon."""
    from assistant import morning
    from assistant.views import settings_of

    horizon = widget["s"]["horizon"]
    row = settings_of(ctx["subject_id"])
    found = morning.latest(ctx["subject_id"])
    config = morning.config(row)
    return {
        "_title": ADVICE_TITLES[horizon],
        "horizon": horizon,
        "on": config["on"],
        "asked": horizon in config["horizons"],  # off in the settings: nothing comes for it
        "ready": bool(row and row.key_set),
        "running": morning.running(ctx["subject_id"]),
        "items": _with_appointments(ctx["subject_id"], morning.items(found["advice"], horizon), found["removed"])
        if found
        else [],
        "at": found["at"] if found else None,
        "settings": reverse("assistant:settings") + "#morning",
    }


def _when(a) -> str:
    from django.utils import formats

    day = formats.date_format(a["start_day"], "D j.n.")
    return day if a["all_day"] else f"{day} {a['start']:%H:%M}–{a['end']:%H:%M}"


def _with_appointments(subject_id, items: list[dict], removed: dict | None = None) -> list[dict]:
    """Each recommendation with the appointments it would leave out (ADR-0182), as far as they still stand in the
    calendar and kindly may delete them there: {"ref", "title", "when"}; the app offers to remove them. Those the
    person already removed with the button go to ``removed``: the app shows the recommendation as done."""
    from planner import external

    removed = removed or {}
    found = [{**i, "cancel": [], "removed": []} for i in items]
    if not any(i.get("appointments") for i in items):
        return [{k: v for k, v in i.items() if k != "appointments"} for i in found]
    today = timezone.localdate()
    near = external.appointments(subject_id, today, today + timedelta(days=7))
    known = {a["ref"]: a for a in near if a["removable"]}
    for item in found:
        named = item.pop("appointments", None) or []
        # the ways there and back go with it (request, 2026-12-15, listed so the person sees them
        named = list(
            dict.fromkeys(named + [w["ref"] for r in named if r in known for w in external.ways(known[r], near)])
        )
        for ref in named:
            if isinstance(removed.get(ref), dict):
                gone = removed[ref]
                item["removed"].append(
                    {"ref": ref, "title": str(gone.get("title") or "–"), "when": str(gone.get("when") or "")}
                )
            elif ref in known:
                a = known[ref]
                item["cancel"].append({"ref": ref, "title": a["title"] or "–", "when": _when(a)})
    return found


def remove_appointments(request, refs) -> bool:
    """The person takes the appointments of a recommendation out of their calendar (ADR-0182): only what the newest
    analysis named, never anything else. What there is to say goes to the messages."""
    from assistant import morning
    from assistant.views import board_of, board_removed
    from core import brand
    from planner import external

    subject_id = request.user.subject_id
    found = morning.latest(subject_id)
    advice = found["advice"] if found else {}
    recommended = [i for horizon in advice for i in morning.items(advice, horizon)]
    board = board_of(subject_id) or {}
    cards = [b for b in board.get("blocks") or [] if b.get("type") == "card"]  # the assistant's widget (ADR-0176)
    named = {r for i in recommended + cards for r in i.get("appointments") or []}
    today = timezone.localdate()
    near = external.appointments(subject_id, today, today + timedelta(days=7))
    named |= {
        w["ref"] for a in near if a["ref"] in named for w in external.ways(a, near)
    }  # their ways (request, 2026-12-15
    removed = external.remove(subject_id, [r for r in refs if r in named])
    entries = [{"ref": a["ref"], "title": a["title"] or "–", "when": _when(a)} for a in removed]
    morning.mark_removed(subject_id, entries)
    board_removed(subject_id, entries)
    _remember_done(subject_id, recommended + cards, entries)
    if not removed:
        messages.error(
            request,
            _("These entries are no longer in your calendar, or %(brand)s may not remove them.")
            % {"brand": brand.name()},
        )
        return False
    messages.success(
        request,
        _("Removed from your calendar: %(names)s.") % {"names": ", ".join(a["title"] or "–" for a in removed)},
    )
    return True


def _remember_done(subject_id, recommended: list[dict], entries: list[dict]) -> None:
    """The assistant remembers when the person did what (request, 2026-12-14: one entry of its memory per
    recommendation, with the time, visible and changeable on its settings page like every entry."""
    from django.utils import formats

    from assistant import memory

    if not entries:
        return
    by_ref = {e["ref"]: e for e in entries}
    now = timezone.localtime()
    at = f"{formats.date_format(now, 'SHORT_DATE_FORMAT')} {now:%H:%M}"
    for item in recommended:
        mine = [by_ref.pop(r) for r in item.get("appointments") or [] if r in by_ref]
        if not mine:
            continue
        names = ", ".join(f"{e['title']} ({e['when']})" for e in mine)
        memory.add(
            subject_id,
            _("%(at)s: following the recommendation “%(title)s”, removed from the calendar: %(names)s.")
            % {"at": at, "title": item.get("title") or item.get("text", "")[:60], "names": names},
        )


def _assistant_chat(widget, ctx):
    """The chat on the start page (ADR-0176): the app reads and sends through the assistant's API."""
    from assistant.views import _ready, settings_of

    row = settings_of(ctx["subject_id"])
    return {"ready": _ready(row), "settings": reverse("assistant:settings")}


def _assistant_board(widget, ctx):
    """What the assistant put on its widget last (ADR-0176, ``set_board``), its blocks as stored."""
    from assistant.views import _ready, board_of, settings_of

    row = settings_of(ctx["subject_id"])
    found = board_of(ctx["subject_id"]) if row else None
    until = None
    if found and found.get("until"):
        until = datetime.fromisoformat(found["until"])
        until = until if timezone.is_aware(until) else timezone.make_aware(until)
    return {
        "_title": (found or {}).get("title") or None,
        "ready": _ready(row),
        "proactive": bool(row and row.proactive),
        "id": (found or {}).get("id", ""),
        "blocks": (found or {}).get("blocks") or [],
        "answers": (found or {}).get("answers") or {},
        "removed": (found or {}).get("removed") or {},
        "at": (found or {}).get("at"),
        "until": until,
        "settings": reverse("assistant:settings"),
    }


def _week_review(widget, ctx):
    from health import review

    return review.week(ctx["subject_id"], found=ctx["changes"]())


BUILDERS = {
    "today": _today,
    "checkin": _checkin,
    "value": _value,
    "chart": _chart,
    "board_chart": _board_chart,
    "connections": _connections,
    "patterns": _patterns,
    "trends": _trends,
    "hrv": _hrv,
    "sleep_regularity": _sleep_regularity,
    "analysis": _analysis,
    "shares": _shares,
    "sources": _sources,
    "quick_entry": _quick_entry,
    "soreness": _soreness,
    "week_review": _week_review,
    "advice": _advice,
    "tasks": tasks_widget.body,
    "assistant_chat": _assistant_chat,
    "assistant_board": _assistant_board,
    "weather": glance.weather,
    "calendar": glance.calendar,
}


def greeting(user, now) -> str:
    """A greeting by the time of day, with the name if the person gave one
    (ADR-0032)."""
    name = (user.first_name or "").strip()
    hour = now.hour
    if 5 <= hour < 11:
        text = _("Good morning, %(name)s") if name else _("Good morning")
    elif 11 <= hour < 18:
        text = _("Hello, %(name)s") if name else _("Hello")
    elif 18 <= hour < 23:
        text = _("Good evening, %(name)s") if name else _("Good evening")
    else:
        text = _("Nice to see you, %(name)s") if name else _("Nice to see you")
    return text % {"name": name} if name else str(text)


def collect(request) -> dict:
    """The person's start page before its widgets are built: the layout (repaired where an old one needs it), the
    choices, and what the widgets share (values of a year, the normal ranges). For the page and for the API
    (home/api.py), so both show the same."""
    from analysis import boards, data
    from health.models import catalogue
    from health.views import _window

    subject_id = request.user.subject_id
    choices = _choices(subject_id)
    from modules.service import active

    choices["quick_entry"] = "nutrition" in active(request.user)
    choices["modules_on"] = active(request.user)  # the quick entry offers acute complaints with its module
    choices["soreness"] = "training" in active(request.user)  # ADR-0081
    # "What's new" is no widget any more but one line below them (design review 2026-12-08, DR-02): the page
    # starts with the person, not with a changelog. Old layouts lose the widget once.
    choices["news"] = False
    simple = request.user.view_mode == "simple"
    layout = _layout(subject_id, choices)
    if any(w.get("type") == "news" for w in layout.widgets):
        layout.widgets = W.clean(layout.widgets, choices)  # "news" is no kind any more
        layout.save(update_fields=["widgets", "updated_at"])
    if simple:  # ADR-0047: a fixed, calm page; the own arrangement stays for the detailed view
        layout = HomeLayout(subject_id=subject_id, widgets=W.simple_defaults(choices))
    if not simple and any(w.get("type") == "checkin" and not (w.get("s") or {}).get("scale") for w in layout.widgets):
        layout.widgets = W.split_checkins(layout.widgets, choices)  # one slider per widget (request, 2026-12-07
        layout.save(update_fields=["widgets", "updated_at"])
    layout.widgets = W.clean(layout.widgets, choices)
    concepts = catalogue()
    features = data.feature_catalogue()
    value_codes = [w["s"].get("code") for w in layout.widgets if w["type"] == "value"]
    matrix_cache = {}

    def compute(config):
        codes = frozenset(boards.codes_of(config))
        since = boards.since_of(config, timezone.localdate())  # DA-09: the window of the chart, not every year
        if (codes, since) not in matrix_cache:
            matrix_cache[(codes, since)] = data.matrix(codes, since=since) if codes else data.matrix([])
        return boards.compute(config, matrix_cache[(codes, since)], features, timezone.localdate())

    from health import review

    found_changes = []

    def week_changes():  # computed once, for the card of the day and the weekly review (ADR-0093)
        if not found_changes:
            found_changes.append(review.changes(subject_id))
        return found_changes[0]

    ctx = {
        "subject_id": subject_id,
        "user": request.user,
        "request": request,
        "choices": choices,
        "concepts": concepts,
        "features": features,
        "compute": compute,
        "changes": week_changes,
    }
    normal = _normal(ctx)
    fresh = [c for c, item in normal.items() if item["fresh"] and c in concepts]
    wanted = [c for c in value_codes if c] + fresh
    # DA-09: a year of these values (and the last day of older ones), not every year
    ctx["daily"] = (
        _window(subject_id, concepts, timezone.localdate() - timedelta(days=365), wanted)[0] if wanted else {}
    )
    return {"layout": layout, "simple": simple, "ctx": ctx, "fresh": fresh, "choices": choices}


@login_required
def home(request):
    """The start page. A person's own page is the app's (ADR-0162; frontend/src/features/home, data: home/api.py);
    the page of an account that accompanies others is still built here (_pro_home)."""
    ensure_subject(request.user.subject_id)
    if request.user.accompanies:
        return _pro_home(request)
    from modules.welcome import needed

    if needed(request.user):  # the guided start, once, after signing up (ADR-0079)
        return redirect("welcome")
    return _APP(request)


def _app():
    from core import spa

    return spa.shell("home", gettext_lazy("Overview"), width="full", charts=True)


_APP = _app()
home.spa_frame = "home"  # type: ignore[attr-defined]  # an address of the app (core.spa.routes)


def _statement(ctx, codes) -> dict | None:
    """The statement of the day at the top (ADR-0071): overall, the one thing
    worth noticing, a link to what can help."""
    from health import assess

    normal = _normal(ctx)
    today = timezone.localdate()
    found = {
        c: assess.assess(ctx["concepts"][c], ctx["daily"].get(c) or {}, normal[c]["latest"], today)
        for c in codes
        if ctx["daily"].get(c)
    }
    from core import circumstances

    said = assess.statement(found, {c: normal[c]["name"] for c in codes}, circumstances.of(ctx["subject_id"]))
    if said and said["link"]:
        said["link"] = reverse("analysis:advice")
    return said


def _early(subject_id) -> list:
    from mind.views import early

    return early(None, subject_id)


def _pro_home(request):
    """A professional's or caring relative's start page (ADR-0035, ADR-0157): the same grid of widgets, about the
    people one accompanies, arranged by the role (sharing/roles.py)."""
    from sharing import dashboard, roles

    user = request.user
    choices = _pro_choices(user)
    if not choices["shares"] and user.is_professional:
        # nobody shares yet: one way in with three steps instead of four empty widgets (5.15)
        return render(
            request,
            "home/pro_start.html",
            {"greeting": greeting(user, timezone.localtime()), "professional": True, "listed": user.listed},
        )
    layout = _layout(user.subject_id, choices, pro=True, user=user)
    from core.medical import allowed as medical_allowed

    alerts = medical_allowed("pro_alerts", user.subject_id)  # a medical part (ADR-0145)
    kinds = W.pro_kinds(user=user)  # ADR-0106: without the list of people outside their range unless switched on
    layout.widgets = W.clean(layout.widgets, choices, kinds)
    used = {w["type"] for w in layout.widgets}
    looks = dashboard.last_looks(choices["shares"]) if "since" in used else None
    entries = dashboard.sort(dashboard.people(user, used, looks), "name")
    by_share = {e["share"].pk: e for e in entries}
    role = roles.of(user)

    def one(w):
        entry = by_share.get(w["s"].get("share"))
        return {"entry": entry, "title": entry["person"].get("name") if entry else ""}

    bodies = {
        "people": lambda w: {
            "entries": entries[: w["s"].get("count", 8)],
            "more": max(0, len(entries) - w["s"].get("count", 8)),
            "alerts": alerts,
        },
        "overview": lambda w: {**dashboard.overview(user, entries, limit=dashboard.OVERVIEW_ROWS), "alerts": alerts},
        "notes": lambda w: {"entries": [e for e in entries if e["notes"]]},
        "person": one,
        "care_today": one,
        "updates": lambda w: dashboard.updates(entries),
        "since": lambda w: {
            "items": dashboard.since(user, entries, looks),
            "unlisted": user.is_professional and user.professional_approved and not user.listed,
        },
        "messages": lambda w: {"talks": dashboard.conversations(entries)},
        "quiet": lambda w: {"entries": dashboard.quiet(entries)},
        "diary_week": lambda w: {
            "entries": [e for e in entries if e.get("diary")],
            "days": next((e["diary"]["cells"] for e in entries if e.get("diary")), []),
        },
        "use_week": lambda w: {"entries": [e for e in entries if e.get("use")]},
        "glucose": lambda w: {"entries": [e for e in entries if e.get("glucose")]},
        "bp_week": lambda w: {"entries": [e for e in entries if e.get("bp")]},
        "training_week": lambda w: {"entries": [e for e in entries if e.get("training")]},
        "tasks": lambda w: {"items": dashboard.tasks(user, entries)},
    }
    shown = [{**w, "kind": kinds[w["type"]], "body": bodies[w["type"]](w)} for w in layout.widgets]
    return render(
        request,
        "home/index.html",
        {
            "greeting": greeting(user, timezone.localtime()),
            "professional": True,
            "relative": user.is_relative,
            "role": role,
            "widgets": shown,
            "kinds": kinds.values(),
            "setup": {
                "layout": layout.widgets,
                "data": {},
                "save_url": reverse("home:save"),
                "columns": W.COLUMNS,
                "sizes": {k: {"min": v.min_size, "max": v.max_size} for k, v in kinds.items()},
                "i18n_place": _("%(name)s: row %(row)s, column %(column)s, %(width)s columns wide"),
            },
            "options": {"shares": [(e["share"].pk, e["person"].get("name") or e["share"].label) for e in entries]},
            "today": timezone.localdate(),
        },
    )


def _chart_kinds():
    from analysis import boards

    return [(k, boards.TYPES[k]) for k in W.CHART_KINDS]


def _groups():
    from analysis import boards

    return [(k, boards.GROUPS[k]) for k in W.GROUPS]


def _options(choices, concepts, features, subject_id):
    """What the settings of the widgets offer."""
    from analysis.features import FAMILY_NAMES
    from analysis.models import Board

    order = list(FAMILY_NAMES)
    feature_rows = sorted(
        ((c, features[c]) for c in choices["features"] if c in features),
        key=lambda cf: (order.index(cf[1].family) if cf[1].family in order else 99, str(cf[1].name)),
    )
    grouped: dict = {}
    for code, feature in feature_rows:
        grouped.setdefault(str(FAMILY_NAMES.get(feature.family, feature.family)), []).append((code, str(feature.name)))
    board_charts = []
    for board in Board.objects.filter(subject_id=subject_id):
        for chart in (board.config or {}).get("charts", []):
            name = chart.get("title") or " · ".join(
                str(features[v["f"]].name) if v["f"] in features else v["f"] for v in chart.get("values", [])
            )
            board_charts.append((f"{board.pk}:{chart['id']}", f"{board.name}: {name}"))
    from analysis.models import AnalysisRun
    from analysis.recipes import RECIPES

    runs = [
        (
            r.pk,
            f"{RECIPES[r.recipe].name if r.recipe in RECIPES else r.recipe} · "
            f"{formats.date_format(timezone.localtime(r.created_at), 'SHORT_DATETIME_FORMAT')}",
        )
        for r in AnalysisRun.objects.filter(pk__in=choices["runs"]).order_by("-created_at")
    ]
    return {
        "scales": list(choices.get("scale_names", {}).items()),
        "concepts": sorted(((c, concepts[c].name) for c in choices["concepts"]), key=lambda cn: str(cn[1])),
        "features": grouped,
        "board_charts": board_charts,
        "runs": runs,
        "normal": [(c, features[c].name) for c in choices.get("normal", []) if c in features],
        "entries": _entry_options(concepts, choices.get("modules_on", frozenset())),
        "illness_fields": list(W.illness_fields().items()),
        "calendars": list(calendar_choices(subject_id).items()),
        "task_places": tasks_widget.places(subject_id),
    }


# the quick entry's frequent choices first (request, 2026-12-12: "unter Gesichtspunkten der usability problematisch")
FREQUENT = ("body", "pressure", "loinc:8310-5", "loinc:2339-0", "tape", "lab")


def _entry_options(concepts, on=frozenset()):
    """The quick entry's choices: the frequent ones, acute complaints (with its module), then every other value by
    area. The app shows them with a search and the areas folded (SettingsDialog)."""
    from health.domains import DOMAINS
    from health.own import enterable

    names = {
        "body": _("Weight and body fat"),
        "pressure": _("Blood pressure"),
        "tape": _("Body fat with the tape measure"),
        "caliper": _("Body fat with the caliper"),
        "lab": _("Laboratory value"),
        "illness": _("Acute complaints: symptoms"),
    }
    frequent = [(key, names.get(key) or concepts[key].name) for key in FREQUENT if key in names or key in concepts]
    if "illness" in on:
        frequent.insert(1, ("illness", names["illness"]))
    groups = [(_("Frequent"), frequent)]
    shown = set(FREQUENT) | {"loinc:29463-7", "loinc:41982-0", "loinc:8480-6", "loinc:8462-4"}
    for area, items in enterable(concepts).items():
        rest = [(c.code, c.name) for c in items if c.code not in shown]
        if rest:
            groups.append((DOMAINS.get(area, area), rest))
    groups.append((_("More for body fat"), [("caliper", names["caliper"])]))
    return groups


# --- Changes -------------------------------------------------------------------------------------


def _store(request, change):
    subject_id = request.user.subject_id
    choices, kinds, pro = _setup(request)
    layout = _layout(subject_id, choices, pro, request.user)
    layout.widgets = W.clean(change(W.clean(layout.widgets, choices, kinds), choices), choices, kinds)
    layout.save(update_fields=["widgets", "updated_at"])
    if not pro:
        tasks_widget.keep_titles(subject_id, layout.widgets)  # titles only from the chosen places (ADR-0177)
    return layout


def place(request, sent: list):
    """Places and sizes as the page sends them (all widgets), checked: the page may move, resize and remove,
    never change settings or add. For the page and the API (home/api.py)."""

    def change(widgets, choices):
        by_id = {w["id"]: w for w in widgets}
        result = []
        for item in sent:
            if isinstance(item, dict) and item.get("id") in by_id:
                old = by_id[item["id"]]
                result.append({**old, **{k: item.get(k) for k in ("x", "y", "w", "h")}})
        return result

    return _store(request, change)


def order_phone(request, ids: list):
    """The order of the widgets on a phone (request, 2026-12-18, apart from the places on a big screen."""
    return _store(request, lambda widgets, choices: W.set_phone_order(widgets, ids))


@login_required
@require_POST
def save(request):
    try:
        body = json.loads(request.body or b"{}")
    except ValueError:
        return HttpResponseBadRequest()
    sent = body.get("widgets") if isinstance(body, dict) else None
    if not isinstance(sent, list):
        return HttpResponseBadRequest()
    return JsonResponse({"widgets": place(request, sent).widgets})


def put(request, kind: str) -> str | None:
    """A new widget of this kind at the top of the person's page; its id, or None when the kind is not theirs.
    For the page and the API."""
    kinds = W.kinds_for(request.user)
    if kind not in kinds:
        return None
    layout = _store(request, lambda widgets, choices: W.add(widgets, kind, choices, kinds))
    return W.newest(layout.widgets) or ""


@login_required
@require_POST
def add(request):
    kind = request.POST.get("type")
    added = put(request, kind)
    if added is None:
        raise Http404
    messages.success(
        request,
        _("“%(name)s” is now at the top of your page. Drag it by its bar to another place, or press “Done”.")
        % {"name": W.kinds_for(request.user)[kind].name},
    )
    return redirect(reverse("home") + f"?edit=1&added={added}")


# what each kind lets the person choose; widgets.clean_settings checks the values themselves
SETTINGS = {
    "value": ("code", "days"),
    "chart": ("kind", "codes", "days", "smooth", "ma", "trend", "curve", "group", "lag", "sums"),
    "trends": ("source", "count"),
    "checkin": ("scale", "course", "note"),
    "analysis": ("run",),
    "hrv": ("code",),
    "board_chart": ("board", "chart"),
    "connections": ("count",),
    "patterns": ("count",),
    "quick_entry": ("entry", "fields"),
    "advice": ("horizon",),
    "assistant_board": ("renew",),
    "weather": ("days", "show"),
    "calendar": ("days", "view", "own", "skip", "colours"),
    "tasks": ("place", "count"),
    "people": ("count",),
    "person": ("share",),
    "care_today": ("share",),
}


def configure(request, wid: str, values: dict) -> bool:
    """The settings of one widget; False when it is not on the person's page. ``values``: typed (numbers, lists,
    true/false), only the keys of the widget's kind count, and widgets.clean_settings checks every value. For the
    page and the API (home/api.py)."""
    found = []

    def change(widgets, choices):
        for widget in widgets:
            if widget["id"] == wid:
                allowed = SETTINGS.get(widget["type"], ())
                widget["s"] = {**widget["s"], **{k: v for k, v in values.items() if k in allowed}}
                found.append(wid)
        return widgets

    layout = _store(request, change)
    for widget in layout.widgets:  # the assistant keeps its widget's rhythm itself (home is the layer above)
        if widget["id"] in found and widget["type"] == "assistant_board":
            from assistant.rhythm import keep_board_hours

            keep_board_hours(request.user.subject_id, widget["s"].get("renew", 24))
    return bool(found)


@login_required
@require_POST
def settings(request, wid):
    post = request.POST
    board, _sep, chart = (post.get("board_chart") or "").partition(":")
    values = {  # the form's fields, typed; configure takes those of the widget's kind
        "code": post.get("code"),
        "days": _number(post.get("days")),
        "kind": post.get("kind"),
        "codes": [c for c in post.getlist("codes") if c],
        "smooth": _number(post.get("smooth")),
        "ma": [_number(m) for m in post.getlist("ma")],
        "trend": post.get("trend") == "on",
        "curve": post.get("curve") == "on",
        "group": post.get("group"),
        "lag": _number(post.get("lag")),
        "sums": post.get("sums") == "on",
        "source": post.get("source"),
        "count": _number(post.get("count")),
        "scale": post.get("scale"),
        "course": post.get("course"),
        "note": post.get("note") == "on",
        "run": _number(post.get("run")),
        "board": _number(board),
        "chart": chart,
        "entry": post.get("entry"),
        "share": _number(post.get("share")),
    }
    configure(request, wid, values)
    return redirect(reverse("home") + "?edit=1")


def _number(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


# --- Quick entry ----------------------------------------------------------------------------------

AMBIGUOUS = gettext_lazy(
    "Is that a number with thousands or with decimals? Please write it without a thousands separator, e.g. 1234 or 1,5."
)


def _decimal(value, concept=None):
    """A typed number (I18N-02): "10.000" steps are ten thousand; for a measured value "1.234" is asked back."""
    from core.numbers import parse_decimal

    return parse_decimal(value, whole=concept is not None and concept.decimals == 0)


def enter(request, post) -> bool:
    """A value entered on the start page from ``post`` (the form's fields): stored like every manual entry
    (health.own, ADR-0040); a laboratory value like on its own page. What there is to say goes to the messages.
    For the page and the API (home/api.py)."""
    from health import own
    from health.models import catalogue
    from health.priority import area_of
    from health.views import _lab_payload, _save_lab

    try:
        day = datetime.strptime(post.get("day") or "", "%Y-%m-%d").date()
    except ValueError:
        day = timezone.localdate()
    if day > timezone.localdate():
        messages.error(request, _("The date lies in the future."))
        return False
    concepts = catalogue()
    if post.get("entry") == "lab":
        concept = concepts.get(post.get("concept"))
        try:
            value = _decimal(post.get("value"), concept)
        except Ambiguous:
            messages.error(request, AMBIGUOUS)
            return False
        if concept is None or "lab" not in (concept.domains or []) or value is None:
            messages.error(request, _("Please choose a laboratory value and enter a number."))
            return False
        if not concept.plausible(value):
            messages.error(
                request,
                _("This value is outside what is plausible for %(name)s. Please check value and unit.")
                % {"name": concept.name},
            )
            return False
        _save_lab(
            request,
            _lab_payload(
                concept,
                {
                    "value": value,
                    "unit": concept.unit,
                    "sampled_on": day,
                    "sampled_time": None,
                    "reference_low": None,
                    "reference_high": None,
                    "lab": "",
                },
            ),
        )
        messages.success(request, _("Saved."))
        return True
    allowed = {c.code: c for items in own.enterable(concepts).values() for c in items}
    values = {}
    for code, concept in allowed.items():
        try:
            value = _decimal(post.get(code), concept)
        except Ambiguous:
            messages.error(request, AMBIGUOUS)
            return False
        if value is None:
            continue
        if not concept.plausible(value):
            messages.error(
                request,
                _("This value is outside what is plausible for %(name)s. Please check value and unit.")
                % {"name": concept.name},
            )
            return False
        values[code] = value
    if not values:
        messages.error(request, _("Please enter at least one value."))
        return False
    now = timezone.localtime()
    moment = datetime.combine(day, now.time().replace(second=0, microsecond=0) if day == now.date() else time(8, 0))
    by_area = {}
    for code, value in values.items():
        by_area.setdefault(area_of(allowed[code]), {})[code] = value
    for area, part in by_area.items():
        record = own.save(request, area, part, moment)
        own.saved_message(request, record)
    return True


@login_required
@require_POST
def quick_entry(request):
    enter(request, request.POST)
    return redirect("home")
