"""
Pages of the analysis engine (ADR-0017): choose a recipe, order it, see the
result. The worker does the work; the pages only write the order.
"""

from __future__ import annotations

from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from core import spa
from core.rls import ensure_subject

from . import advice, boards, data, methods, present
from .models import AnalysisRun, Board
from .recipes import RECIPES, validate
from .schedule import DAILY, daily, daily_discovery, daily_run  # noqa: F401 - used by the start page too

MAX_OPEN_RUNS = 3
HIGHLIGHTS = 6  # connections on the analysis page
OPEN = (AnalysisRun.Status.QUEUED, AnalysisRun.Status.RUNNING)


def _recipe_or_404(key):
    recipe = RECIPES.get(key)
    if recipe is None or not recipe.listed:
        raise Http404
    return recipe


def _since(run):
    """The first day an analysis looked at: its dot plots need no older values (DA-09)."""
    return run.data_from if run is not None else None


# The analyses kindly makes itself every day (ADR-0020, ADR-0026): those that need no choice by the person.
def tab_links(subject_id) -> list[dict]:
    """The tabs of the workspace above every analysis page; for the API."""
    return [
        {"key": "trends", "name": str(_("Trends")), "href": reverse("analysis:trends")},
        {"key": "explore", "name": str(_("Explore")), "href": reverse("analysis:explore")},
        *(
            {"key": str(t.pk), "name": t.name, "href": reverse("analysis:board", args=[t.pk])}
            for t in _tabs(subject_id)
        ),
    ]


def overview_data(request) -> dict:
    """The page "Analyses" for the API. What the analyses say comes in the words and small drawings of their own
    templates (ADR-0162, addendum 6): one wording on every page, escaped there."""
    from django.template.loader import render_to_string
    from django.utils import formats
    from django.utils.translation import ngettext

    subject_id = request.user.subject_id
    ensure_subject(subject_id)
    features = data.feature_catalogue()
    today = daily(subject_id)
    current, updating = today["discover"]
    cards, page, patterns, timing = [], None, [], []
    if current is not None and current.result:
        page = present.discovery_of(current, features)
        patterns = present.pattern_cards(
            current.result.get("patterns", []), features, twins=present.twin_groups(current.result)
        )
        timing = present.timing_cards(
            current.result.get("timing", []), features, twins=present.twin_groups(current.result)
        )
        cards = present.highlights(page, HIGHLIGHTS)
        codes = {c for f in cards for c in (f["first_code"], f["second_code"])}
        frame = data.matrix(codes, since=_since(current)) if codes else None
        for f in cards:
            f["picture"] = present.dotplot(
                methods.thirds(frame, f["first_code"], f["second_code"], f["lag"]), f, features
            )
    runs = list(
        AnalysisRun.objects.filter(subject_id=subject_id)
        .exclude(requested_by=AnalysisRun.Requester.AUTO)
        .order_by("-created_at")
        .defer("result")[:30]
    )  # the list shows name and state only (ZUG-06)
    status = present.daily_status(today, features)
    trend_run = today["trends"][0]
    trend_cards = (
        present.trend_cards(trend_run.result, features, striking_size(subject_id))["cards"][:3]
        if trend_run and trend_run.result
        else []
    )

    def html(name, context):
        return render_to_string(f"analysis/{name}.html", context, request=request).strip()

    normal, sleep = status["normal"], status["sleep"]
    from core import circumstances

    now = circumstances.of(subject_id)
    shown_advice, advice_notes = advice.suggest(status, now)
    # in a pregnancy and after a birth, a higher resting pulse and a lower HRV are expected: no hint to rest more
    expected = bool(now & {circumstances.PREGNANT, circumstances.POSTPARTUM})
    main_count = page["main_count"] if page else 0
    state = "cards" if cards else "nothing" if current else "first" if updating else "empty"
    return {
        "tabs": tab_links(subject_id),
        "recovery": {
            "courses": reverse("analysis:run", args=[normal["run"].pk]) if normal else "",
            "together": str(normal["together"] or "") if normal and not expected else "",
            "items": [
                {
                    "name": str(i["name"]),
                    "text": str(i["text"]),
                    "attention": bool(i["attention"]),
                    "fresh": bool(i["fresh"]),
                }
                for i in (normal["items"] if normal else [])
            ],
            "sleep": {"text": str(sleep["text"]), "href": reverse("analysis:run", args=[sleep["run"].pk])}
            if sleep
            else None,
        }
        if normal or sleep
        else None,
        "advice": [advice_row(a) for a in shown_advice],
        "advice_notes": advice_notes,
        "as_of": html("_as_of", {"current": current, "updating": updating}),
        "state": state,
        "connections": [
            {
                "card": html("_connection_card", {"f": f, "current": current}),
                "x": f["first_code"],
                "y": f["second_code"],
                "lag": f["lag"],
            }
            for f in cards
        ],
        "all_found": {
            "label": ngettext(
                "See the connection worth a closer look and everything else found",
                "See all %(n)s connections worth a closer look and everything else found",
                main_count,
            )
            % {"n": main_count},
            "href": reverse("analysis:run", args=[current.pk]),
        }
        if current
        else None,
        "timing": [{"kind": t["kind"], "text": str(t["text"]), "note": str(t["note"])} for t in timing],
        "patterns": [
            {"card": html("_pattern_card", {"p": p}), "explore": reverse("analysis:explore") + "?pattern=" + p["code"]}
            for p in patterns
        ],
        "trends": [html("_trend_card", {"c": c}) for c in trend_cards],
        "recipes": [
            {
                **recipe_row(r),
                "today": reverse("analysis:run", args=[today[r.key][0].pk])
                if r.key in today and today[r.key][0]
                else "",
                "daily": r.key in today,
                "start": reverse("analysis:new", args=[r.key]),
            }
            for r in RECIPES.values()
            if r.listed
        ],
        "runs": [
            {
                "started": formats.date_format(timezone.localtime(item.created_at), "SHORT_DATETIME_FORMAT"),
                "name": str(RECIPES[item.recipe].name) if item.recipe in RECIPES else item.recipe,
                "status": str(item.get_status_display()),
                "href": reverse("analysis:run", args=[item.pk]),
            }
            for item in runs
        ],
        "links": {
            "advice": reverse("analysis:advice"),
            "energy": reverse("analysis:energy"),
            "trends": reverse("analysis:trends"),
            "enter": reverse("entry"),
            "sources": reverse("sources:index"),
        },
    }


def advice_row(a) -> dict:
    return {
        "key": a.key,
        "title": str(a.title),
        "text": str(a.text),
        "more": str(a.more),
        "evidence": str(a.evidence),
        "condition": str(a.condition),
        "rests": a.rests,
        "sources": [{"label": str(citation), "url": url} for citation, url in a.sources],
    }


def recipe_row(recipe) -> dict:
    return {
        "key": recipe.key,
        "name": str(recipe.name),
        "description": str(recipe.description),
        "method": str(recipe.method),
        "sources": [{"label": str(source.label), "url": source.url} for source in recipe.sources],
    }


# The analysis pages are pages of the app (ADR-0162; frontend/src/features/analysis); their data: analysis/api.py.
# One frame: the app goes from one to the other without loading; the charts of a result need the chart library.
_PAGE = spa.shell("analysis", _("Analyses"), charts=True)
index = _PAGE


def recipe_form(user, key) -> dict:
    """What the form of an analysis with own choices needs; for the API."""
    recipe = _recipe_or_404(key)
    ensure_subject(user.subject_id)
    features = data.features_with_data(user.subject_id)
    return {
        **recipe_row(recipe),
        "fields": [
            {
                "name": p.name,
                "label": str(p.label),
                "feature": p.kind == "feature",
                "help": str(p.help),
                "value": "" if p.default is None else str(p.default),
            }
            for p in recipe.params
        ],
        "features": [{"code": code, "name": str(feature.name)} for code, feature in features.items()],
    }


def order(user, key, raw) -> tuple[AnalysisRun | None, list]:
    """Order an analysis with the person's choices: (the order, []) or (None, what is wrong)."""
    recipe = _recipe_or_404(key)
    ensure_subject(user.subject_id)
    params, errors = validate(recipe, raw, data.features_with_data(user.subject_id))
    open_runs = (
        AnalysisRun.objects.filter(subject_id=user.subject_id, status__in=OPEN)
        .exclude(requested_by=AnalysisRun.Requester.AUTO)
        .count()
    )
    if open_runs >= MAX_OPEN_RUNS:
        errors.append(_("Please wait until your analyses are done before starting more."))
    if errors:
        return None, [str(e) for e in errors]
    return (
        AnalysisRun.objects.create(
            subject_id=user.subject_id,
            recipe=recipe.key,
            recipe_version=recipe.version,
            params=params,
            requested_by=AnalysisRun.Requester.PERSON,
        ),
        [],
    )


@login_required
def new(request, key):
    _recipe_or_404(key)
    if request.method != "POST":
        return _PAGE(request)
    made, errors = order(request.user, key, request.POST)
    if made is None:
        for error in errors:
            messages.error(request, error)
        return redirect("analysis:new", key)
    return redirect("analysis:run", made.pk)


new.spa_frame = "analysis"  # type: ignore[attr-defined]  # an address of the app (core.spa.routes)


def _name(features, code):
    feature = features.get(code)
    return str(feature.name) if feature else code


def _unit(features, code):
    from health.units import label

    feature = features.get(code)
    return label(feature.unit) if feature else ""


def run_data(request, pk) -> dict:
    """The result of one analysis for the API: its words as the template says them, the charts as data."""
    from django.template.loader import render_to_string

    item = get_object_or_404(AnalysisRun, pk=pk, subject_id=request.user.subject_id)
    recipe = RECIPES.get(item.recipe)
    features = data.feature_catalogue()
    context = {
        "run": item,
        "recipe": recipe,
        "pending": item.status in (AnalysisRun.Status.QUEUED, AnalysisRun.Status.RUNNING),
    }
    result = item.result or {}
    params = item.params or {}
    if "x" in params:
        context.update(
            x=_name(features, params["x"]), y=_name(features, params["y"]), y_unit=_unit(features, params["y"])
        )
    if item.recipe == "discover" and result:
        context["discovery"] = present.discovery(result, features)
        context["rarely_changing"] = [_name(features, code) for code in result.get("rarely_changing", [])]
    if item.recipe == "association" and result:
        fx, fy = features.get(params["x"]), features.get(params["y"])
        context["lags"] = [
            present.finding({**row, "x": params["x"], "y": params["y"]}, features)
            if "effect" in row
            else {**row, "when": present.timing(fx, fy, row["lag"])}
            for row in result.get("lags", [])
        ]
    if item.recipe == "hrv_baseline" and result.get("days"):
        from datetime import date

        context["chart"] = {"band": result["days"], "unit": "ms", "decimals": 0}
        context["latest_day"] = date.fromisoformat(result["latest"]["day"])
    if item.recipe == "normal_ranges" and result.get("values"):
        context["normal"] = present.normal_status(item, features)
        if context["normal"]:
            context["normal_charts"] = [{**i["chart"], "band": i["days"]} for i in context["normal"]["items"]]
    if item.recipe == "trends" and result:
        context["trends"] = present.trend_cards(result, features, striking_size(item.subject_id))
        context["rarely_changing"] = [_name(features, code) for code in result.get("rarely_changing", [])]
    if item.recipe == "events" and result:
        context["event_cards"] = present.event_cards(result, features, request.user.subject_id)
    if item.recipe == "seasons" and result:
        context["season_cards"] = present.season_cards(result, features)
    if item.recipe == "compare":
        context["when"] = present.timing(
            features.get(params.get("x")), features.get(params.get("y")), params.get("lag", 0)
        )
    context["param_rows"] = [
        (p.label, _name(features, params[p.name]) if p.kind == "feature" else params.get(p.name))
        for p in (recipe.params if recipe else ())
        if p.name in params
    ]
    before, _marker, after = render_to_string("analysis/_run_body.html", context, request=request).partition(
        "<!--charts-->"
    )
    charts = []
    if context.get("chart"):
        charts = [{"title": "", "text": "", "attention": False, "chart": context["chart"]}]
    elif context.get("normal"):
        charts = [
            {"title": str(i["name"]), "text": str(i["text"]), "attention": bool(i["attention"]), "chart": chart}
            for i, chart in zip(context["normal"]["items"], context["normal_charts"], strict=True)
        ]
    meta = str(item.get_status_display())
    if item.data_from:
        from django.utils import formats

        meta = (
            _("Your data from %(start)s to %(end)s")
            % {
                "start": formats.date_format(item.data_from, "SHORT_DATE_FORMAT"),
                "end": formats.date_format(item.data_to, "SHORT_DATE_FORMAT"),
            }
            + " · "
            + meta
        )
    return {
        "title": str(recipe.name) if recipe else item.recipe,
        "meta": meta,
        "pending": context["pending"],
        "before": before.strip(),
        "charts": charts,
        "after": after.strip(),
        "about": render_to_string("analysis/_run_about.html", context, request=request).strip(),
    }


@login_required
def run(request, pk):
    get_object_or_404(AnalysisRun, pk=pk, subject_id=request.user.subject_id)
    return _PAGE(request)


run.spa_frame = "analysis"  # type: ignore[attr-defined]


@login_required
@require_POST
def delete(request, pk):
    item = get_object_or_404(AnalysisRun, pk=pk, subject_id=request.user.subject_id)
    item.delete()
    messages.success(request, _("The analysis is deleted."))
    return redirect("analysis:index")


# --- The workspace (ADR-0021) ------------------------------------------------------------------------


def _tabs(subject_id):
    """The person's tabs; the starting tabs once there is data for them."""
    tabs = list(Board.objects.filter(subject_id=subject_id))
    if not tabs:
        available = data.stored_features()
        for position, (name, config) in enumerate(boards.defaults(available), start=1):
            tabs.append(Board.objects.create(subject_id=subject_id, name=name, position=position, config=config))
    return tabs


def _board_or_404(request, pk):
    return get_object_or_404(Board, pk=pk, subject_id=request.user.subject_id)


def _compute(config, features):
    codes = boards.codes_of(config)
    today = timezone.localdate()
    frame = data.matrix(codes, since=boards.since_of(config, today)) if codes else data.matrix([])
    return boards.compute(config, frame, features, today)


def board_page(request, pk) -> dict:
    """A tab of the workspace for the API: its settings and what the chart editor offers."""
    ensure_subject(request.user.subject_id)
    item = _board_or_404(request, pk)
    features = data.feature_catalogue()
    available = data.stored_features(request.user.subject_id) & set(features)
    return {
        "tabs": tab_links(request.user.subject_id),
        "id": item.pk,
        "name": item.name,
        "config": boards.clean(item.config, available),
        "options": boards.options(features, available),
        "named": data.named_periods(request.user.subject_id),
    }


def board_charts(request, pk) -> dict:
    """What the charts of a tab show."""
    item = _board_or_404(request, pk)
    features = data.feature_catalogue()
    config = boards.clean(item.config, data.stored_features(request.user.subject_id) & set(features))
    return _compute(config, features)


def save_board(request, pk, config) -> dict:
    """Store the tab as the app sends it, checked, and answer with what its charts now show."""
    item = _board_or_404(request, pk)
    features = data.feature_catalogue()
    item.config = boards.clean(config, data.stored_features(request.user.subject_id) & set(features))
    item.save(update_fields=["config", "updated_at"])
    return {"config": item.config, "data": _compute(item.config, features)}


def rename_board(request, pk, name) -> bool:
    item = _board_or_404(request, pk)
    name = str(name or "").strip()[:60]
    if not name:
        return False
    item.name = name
    item.save(update_fields=["name", "updated_at"])
    return True


_BOARD = spa.shell("board", _("Analyses"), width="full", charts=True)


@login_required
def board(request, pk):
    """A tab of the workspace is a page of the app (ADR-0162); only one's own."""
    _board_or_404(request, pk)
    return _BOARD(request)


board.spa_frame = "board"  # type: ignore[attr-defined]  # an address of the app (core.spa.routes)


def new_tab(request) -> Board | None:
    """An empty tab of the workspace; None (and why, as a message) at the limit."""
    subject_id = request.user.subject_id
    ensure_subject(subject_id)
    tabs = _tabs(subject_id)
    if len(tabs) >= boards.MAX_BOARDS:
        messages.error(request, _("At most %(n)s tabs.") % {"n": boards.MAX_BOARDS})
        return None
    return Board.objects.create(
        subject_id=subject_id,
        name=_("New tab"),
        position=max((t.position for t in tabs), default=0) + 1,
        config=boards.clean({}, set()),
    )


@login_required
@require_POST
def board_new(request):
    item = new_tab(request)
    return redirect("analysis:board", item.pk) if item else redirect("analysis:index")


@login_required
@require_POST
def board_rename(request, pk):
    rename_board(request, pk, request.POST.get("name", ""))
    return redirect("analysis:board", pk)


@login_required
@require_POST
def board_delete(request, pk):
    item = _board_or_404(request, pk)
    item.delete()
    messages.success(request, _("The tab is deleted."))
    return redirect("analysis:index")


def add_finding(request, x, y, lag: int) -> Board | None:
    """A connection of the discovery as a chart X against Y, on the tab for connections (made if there is none);
    None when one of the two is not a value of the person's."""
    subject_id = request.user.subject_id
    ensure_subject(subject_id)
    features = data.feature_catalogue()
    available = data.stored_features(request.user.subject_id) & set(features)
    if x not in available or y not in available:
        return None
    name = _("Connections")
    tabs = _tabs(subject_id)
    item = next((t for t in tabs if t.name == name), None)
    if item is None:
        item = Board.objects.create(
            subject_id=subject_id,
            name=name,
            position=max((t.position for t in tabs), default=0) + 1,
            config=boards.clean({}, set()),
        )
    config = boards.clean(item.config, available)
    number = max((int(c["id"][1:]) for c in config["charts"]), default=0) + 1
    config["charts"].insert(
        0,
        {
            "id": f"c{number}",
            "type": "scatter",
            "x": {"f": x, "t": "none"},
            "values": [{"f": y, "t": "none"}],
            "lag": lag,
            "width": 1,
        },
    )
    item.config = boards.clean(config, available)
    item.save(update_fields=["config", "updated_at"])
    return item


@login_required
@require_POST
def board_add_finding(request):
    try:
        lag = int(request.POST.get("lag", 0))
    except ValueError:
        lag = 0
    item = add_finding(request, request.POST.get("x"), request.POST.get("y"), lag)
    if item is None:
        raise Http404
    return redirect("analysis:board", item.pk)


# --- Exploring freely (ADR-0023) ---------------------------------------------------------------------


def explore_page(request) -> dict:
    """What exploring needs (ADR-0023): the values to tick and the choices of the charts. Nothing is stored until
    the person saves the view as a tab."""
    ensure_subject(request.user.subject_id)
    features = data.feature_catalogue()
    available = data.stored_features(request.user.subject_id) & set(features)
    return {
        "tabs": tab_links(request.user.subject_id),
        "options": boards.options(features, available),
        "max_window": boards.MAX_WINDOW,
        "first_day": (data.first_day() or timezone.localdate()).isoformat(),
        "named": data.named_periods(request.user.subject_id),
    }


explore = spa.shell("explore", _("Explore"), width="full", charts=True)

MAX_NAMED_PERIODS = 20


def add_period(user, name, start, end) -> tuple[list | None, str]:
    """Keep a window under a name (ADR-0028): (all named periods, ""), (they, why not) at the limit, or (None, "")
    when name or days are missing."""
    from .models import NamedPeriod

    subject_id = user.subject_id
    ensure_subject(subject_id)
    name = name.strip()[:60] if isinstance(name, str) else ""
    first, last = boards._day(start), boards._day(end)
    if not name or not first or not last:
        return None, ""
    if NamedPeriod.objects.filter(subject_id=subject_id).count() >= MAX_NAMED_PERIODS:
        return data.named_periods(subject_id), _("At most %(n)s named periods.") % {"n": MAX_NAMED_PERIODS}
    NamedPeriod.objects.create(subject_id=subject_id, name=name, start=min(first, last), end=max(first, last))
    return data.named_periods(subject_id), ""


def delete_period(user, pk) -> list:
    from .models import NamedPeriod

    ensure_subject(user.subject_id)
    NamedPeriod.objects.filter(subject_id=user.subject_id, pk=pk).delete()
    return data.named_periods(user.subject_id)


def save_exploration(user, config, name) -> tuple[Board | None, str]:
    """The current exploration as a new tab: (the tab, "") or (None, why not)."""
    subject_id = user.subject_id
    ensure_subject(subject_id)
    tabs = _tabs(subject_id)
    if len(tabs) >= boards.MAX_BOARDS:
        return None, _("At most %(n)s tabs.") % {"n": boards.MAX_BOARDS}
    features = data.feature_catalogue()
    config = boards.clean(config, data.stored_features(subject_id) & set(features))
    name = str(name or "").strip()[:60] or _("New tab")
    return (
        Board.objects.create(
            subject_id=subject_id, name=name, config=config, position=max((t.position for t in tabs), default=0) + 1
        ),
        "",
    )


# --- Trends (ADR-0026) -----------------------------------------------------------------------------------

TREND_PERIODS = (30, 90, 180, 365, 730, 0)  # 0: all data
MAX_TRENDS = 12


def clean_trends(items, available) -> list:
    """The watched trends as they may be stored: own values, known periods."""
    result, seen = [], set()
    for item in (items if isinstance(items, list) else [])[: MAX_TRENDS * 2]:
        if not isinstance(item, dict) or item.get("code") not in available or item["code"] in seen:
            continue
        days = item.get("days")
        seen.add(item["code"])
        result.append(
            {"code": item["code"], "days": days if days in TREND_PERIODS and not isinstance(days, bool) else 90}
        )
    return result[:MAX_TRENDS]


def striking_size(subject_id) -> float:
    """The person's threshold for striking trends (ADR-0027)."""
    from .models import TrendList

    size = TrendList.objects.filter(subject_id=subject_id).values_list("striking_size", flat=True).first()
    return size if size in methods.STRIKING_SIZES else methods.STRIKING_SIZE


def watched_trends(subject_id, available) -> list:
    from .models import TrendList

    entry = TrendList.objects.filter(subject_id=subject_id).first()
    return clean_trends(entry.items if entry else [], available)


def trends_data(request) -> dict:
    """Striking trends of the day and the trends the person watches, each with a period to choose; for the API.
    The charts come from the explore data (chart_data)."""
    from itertools import groupby

    from django.template.loader import render_to_string
    from django.utils import formats
    from django.utils.text import capfirst
    from django.utils.translation import ngettext

    subject_id = request.user.subject_id
    ensure_subject(subject_id)
    features = data.feature_catalogue()
    available = data.stored_features(request.user.subject_id) & set(features)
    run, updating = daily_run(subject_id, "trends")
    size = striking_size(subject_id)
    found = present.trend_cards(run.result, features, size) if run and run.result else {"cards": [], "flat": []}
    mine = watched_trends(subject_id, available)
    names = {c: present.short_name(features[c], c) for c in available}
    for item in mine:
        item["name"] = names.get(item["code"], item["code"])
    watched = {m["code"] for m in mine}
    for card in found["cards"]:
        card["watched"] = card["code"] in watched

    def size_label(value):
        word = _("small change") if value < 0.3 else _("noticeable change") if value < 0.6 else _("large change")
        label = _("%(n)s SD") % {"n": formats.number_format(value, 1)}
        return f"{word} ({label}{', ' + _('default') if value == methods.STRIKING_SIZE else ''})"

    flat = found["flat"]
    return {
        "tabs": tab_links(subject_id),
        "as_of": render_to_string(
            "analysis/_as_of.html",
            {"current": {"finished_at": run.finished_at} if run else None, "updating": updating},
            request=request,
        ).strip(),
        "state": "cards" if found["cards"] else "nothing" if run else "first" if updating else "empty",
        "size": size,
        "sizes": [{"value": value, "label": size_label(value)} for value in methods.STRIKING_SIZES],
        "cards": [
            {
                "code": c["code"],
                "name": str(c["name"]),
                "days": c["window"],
                "text": str(capfirst(c["text"])),
                "watched": c["watched"],
            }
            for c in found["cards"]
        ],
        "flat": {
            "summary": ngettext("%(n)s value without a clear trend", "%(n)s values without a clear trend", len(flat))
            % {"n": len(flat)},
            "names": ", ".join(flat),
        }
        if flat
        else None,
        "mine": mine,
        "can_add": len(mine) < MAX_TRENDS,
        "options": [
            {"area": area, "values": [{"code": v["code"], "name": v["name"]} for v in values]}
            for area, values in groupby(boards.options(features, available)["values"], key=lambda v: v["area"])
        ],
        "periods": list(TREND_PERIODS),
        "first_day": (data.first_day() or timezone.localdate()).isoformat(),
    }


def save_trends(user, items) -> list:
    """The trends the person watches, as they may be stored; for the API."""
    from .models import TrendList

    ensure_subject(user.subject_id)
    features = data.feature_catalogue()
    found = clean_trends(items, data.stored_features(user.subject_id) & set(features))
    TrendList.objects.update_or_create(subject_id=user.subject_id, defaults={"items": found})
    return found


def save_striking_size(user, size) -> bool:
    """The threshold for striking trends; False when it is not one of the offered ones."""
    from .models import TrendList

    if size not in methods.STRIKING_SIZES:
        return False
    ensure_subject(user.subject_id)
    TrendList.objects.update_or_create(subject_id=user.subject_id, defaults={"striking_size": size})
    return True


def chart_data(user, config) -> dict:
    """What a configuration of charts shows, without storing it: the checked configuration and its data."""
    features = data.feature_catalogue()
    config = boards.clean(config, data.stored_features(user.subject_id) & set(features))
    return {"config": config, "data": _compute(config, features)}


# The trends tab is a page of the app; it fills the window like the workspace
trends = spa.shell("trends", _("Trends"), width="full", charts=True)


@login_required
@require_POST
def trends_size(request):
    """The threshold for striking trends, chosen on the trends tab (a form without the app)."""
    try:
        size = float(request.POST.get("size", ""))
    except ValueError:
        return HttpResponseBadRequest()
    if not save_striking_size(request.user, size):
        return HttpResponseBadRequest()
    return redirect("analysis:trends")


def watched_trend_cards(subject_id, features) -> list:
    """The watched trends, tested now over their own period (for the start
    page)."""
    import pandas as pd

    mine = watched_trends(subject_id, data.stored_features(subject_id) & set(features))
    if not mine:
        return []
    longest = 0 if any(not m["days"] for m in mine) else max(m["days"] for m in mine)
    frame = data.matrix(
        {m["code"] for m in mine}, since=timezone.localdate() - timedelta(days=longest + 1) if longest else None
    )
    cards = []
    for m in mine:
        if m["code"] not in frame or not len(frame.index):
            continue
        series = frame[m["code"]]
        part = series[series.index > frame.index.max() - pd.Timedelta(days=m["days"])] if m["days"] else series
        result = methods.trend_test(part)
        if result is None:
            continue
        card = present.trend_card(
            {
                "code": m["code"],
                "window": m["days"],
                **result,
                "size": 0.0,
                "direction": methods.trend_words(result),
                "series": methods._trend_series(part, m["days"]),
            },
            features,
        )
        if card:
            cards.append(card)
    return cards


# All suggestions with their sources (ADR-0034): a page of the app; analysis/api.py hands out advice.ALL
advice_page = _PAGE


# --- Energy and weight (ADR-0039) --------------------------------------------------------------------


def _energy_series():
    """{day: value} of intake, energy burned (watch) and weight from the stored features."""
    from .features import BURNED, INTAKE, WEIGHT

    frame = data.matrix([INTAKE, BURNED, WEIGHT])

    def column(code):
        if frame.empty or code not in frame:
            return {}
        known = frame[code].dropna()
        return {ts.date(): float(v) for ts, v in known.items()}

    return column(INTAKE), column(BURNED), column(WEIGHT)


def energy_data(request) -> dict:
    """Energy burned estimated from the food diary and the weight, with its range, the rules it needs and the
    comparison with the watch; for the API, in the words of its template."""
    from datetime import timedelta

    from django.template.loader import render_to_string

    from . import energy as model

    ensure_subject(request.user.subject_id)
    intake, burned, weight = _energy_series()
    yesterday = timezone.localdate() - timedelta(days=1)
    current = model.estimate(intake, burned, weight, yesterday)
    latest = current
    if not current["ok"]:  # the last window that met the rules, if any
        values, _gaps = model.series(intake, burned, weight)
        if values:
            latest = model.estimate(intake, burned, weight, max(values))
    has_tab = Board.objects.filter(subject_id=request.user.subject_id, name=_("Energy and weight")).exists()
    context = {
        "current": current,
        "latest": latest if latest["ok"] else None,
        "rules": model,
        "window": model.WINDOW,
        "min_days": int(model.MIN_DIARY_SHARE * model.WINDOW + 0.999),
    }
    return {
        "document": render_to_string("analysis/_energy_body.html", context, request=request).strip(),
        "has_tab": has_tab,
    }


def add_energy_tab(request) -> Board | None:
    """Add the starting tab "Energy and weight" to the workspace; None (and why, as a message) when it cannot."""
    ensure_subject(request.user.subject_id)
    name = _("Energy and weight")
    found = dict(boards.defaults(data.stored_features(request.user.subject_id)))
    if name not in found:
        messages.error(request, _("There are no values for this tab yet."))
        return None
    position = Board.objects.filter(subject_id=request.user.subject_id).count() + 1
    if position > boards.MAX_BOARDS:
        messages.error(request, _("At most %(n)s tabs.") % {"n": boards.MAX_BOARDS})
        return None
    return Board.objects.create(subject_id=request.user.subject_id, name=name, position=position, config=found[name])


energy = _PAGE


@login_required
@require_POST
def energy_tab(request):
    tab = add_energy_tab(request)
    return redirect("analysis:board", tab.pk) if tab else redirect("analysis:energy")
