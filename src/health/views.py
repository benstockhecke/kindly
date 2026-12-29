"""
Pages on the common model (ADR-0015): my values, a quantity's history,
trainings (linked across sources) and laboratory values (manual entry).
User area only (ADR-0012).

Charts follow later (a chart library is a new dependency, Ben decides);
these pages show tables.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import datetime, timedelta

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import Http404
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import formats, timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_POST

from core import signals
from core.rls import ensure_subject
from core.routers import DATABASE
from sources import registry
from sources.models import RawRecord
from sources.sync import payload_hash

from . import priority
from .domains import DOMAINS
from .linking import JOINED, KINDS, METHODS, REJECTED, TRAINING, chosen, resolve
from .manual import ACCOUNT, LAB_RESULT, SOURCE
from .mapping import map_pending
from .models import ChartAxes, Concept, Episode, EpisodeLink, LinkingChoice, MonthView, Observation, catalogue
from .priority import area_of
from .units import label as unit_label
from .units import shown_unit

HISTORY_DAYS = 365


def source_label(source: str) -> str:
    try:
        return str(registry.get(source).label)
    except registry.UnknownSource:
        return source


def as_entered(value) -> str:
    """A number as the person typed it: 62 stays 62, 5.4 becomes 5,4."""
    if value is None:
        return ""
    value = float(value)
    return formats.number_format(int(value) if value.is_integer() else value)


def fmt(value: float, concept: Concept, decimals: int | None = None) -> str:
    """The value with the concept's decimals (or ``decimals``), in the language's number format
    (with thousands separators: 10.083). Durations carry their unit ("7 h 30 min"; see units.shown_unit)."""
    from .units import CLOCK_CODES, amount, is_duration

    if is_duration(concept.unit, concept.code) or concept.code in CLOCK_CODES:
        return amount(value, concept.unit, concept.decimals, code=concept.code)
    decimals = concept.decimals if decimals is None else decimals
    return formats.number_format(round(value, decimals), decimals, force_grouping=True)


def chart_units(concept: Concept) -> dict:
    """How the charts write the value (chartkit.amount): its unit, and whether it is a duration or a time of day."""
    from .units import CLOCK_CODES, DURATION_UNITS, is_duration

    return {
        "unit": unit_label(concept.unit),
        "code": concept.code,
        "duration": DURATION_UNITS[concept.unit] if is_duration(concept.unit, concept.code) else None,
        "clock": "h" if concept.code in CLOCK_CODES else None,
    }


def short_name(concept: Concept) -> str:
    """The name without its explanation in brackets ("HRV (night average,
    RMSSD)" -> "HRV"), for tiles; the full name is shown on hover and on the
    value's page."""
    import re

    shorter = re.sub(r"\s*\([^)]*\)\s*$", "", concept.name)
    return shorter or concept.name


# Areas on "My values", in this order; CPAP's values form their own area.
AREA_ORDER = [
    "mind",
    "sleep",
    "breathing",
    "vitals",
    "stress",
    "activity",
    "training",
    "body",
    "nutrition",
    "habits",
    "environment",
    "lab",
]
# The tiles at the top: the values most people look at first (if there is data).
KEY_VALUES = [
    "loinc:93832-4",
    "kindly:sleep.score",
    "kindly:hrv.night_rmssd",
    "loinc:40443-4",
    "loinc:41950-7",
    "kindly:cpap.ahi",
    "kindly:stress.avg",
    "kindly:body_battery.max",
]
SERIES_DAYS = 365


def _daily(subject_id, concepts: dict, codes=None, since=None, where=None) -> dict:
    """{code: {day: (value, source)}} for the person's quantities (all
    sources and episodes, one value per day, health/series.py), from
    ``since`` on if given (DA-09: a page reads its window, not every year)."""
    from .series import per_day

    rows = Observation.objects.filter(subject_id=subject_id)
    if codes is not None:
        rows = rows.filter(concept_id__in=codes)
    if since is not None:
        rows = rows.filter(day__gte=since)
    if where is not None:
        rows = rows.filter(where)
    data = per_day(
        rows.values("concept_id", "day", "value", "source", "provenance"), prefer=priority.for_concepts(concepts)
    )
    return {code: days for code, days in data.items() if code in concepts and concepts[code].kind == "quantity"}


def _window(subject_id, concepts: dict, since, codes=None) -> tuple[dict, dict]:
    """The values of the window from ``since`` on, plus the last day of
    values older than that (a laboratory value from two years ago still has
    its tile), and per value the number of days with data. The amount read
    stays the same however many years there are (DA-09): an aggregate in the
    database instead of every row."""
    from django.db.models import Count, Max, Q

    rows = Observation.objects.filter(subject_id=subject_id)
    if codes is not None:
        rows = rows.filter(concept_id__in=list(codes))
    summary = {
        code: (last, n)
        for code, last, n in rows.order_by()
        .values("concept_id")
        .annotate(last=Max("day"), n=Count("day", distinct=True))
        .values_list("concept_id", "last", "n")
        if code in concepts and concepts[code].kind == "quantity"
    }
    daily = _daily(subject_id, concepts, list(summary), since=since) if summary else {}
    older = [(code, last) for code, (last, _n) in summary.items() if last < since]
    if older:
        condition = Q()
        for code, last in older:
            condition |= Q(concept_id=code, day=last)
        daily.update(_daily(subject_id, concepts, where=condition))  # only their last day
    return daily, {code: n for code, (_last, n) in summary.items()}


EVENT_VALUES = {
    "kindly:women.bleeding",
    "kindly:women.cramps",
    "kindly:women.lh",
    "kindly:body.headache",
    "kindly:mind.selfharm",
    "kindly:q.selfharm_item",
}


def overview(request) -> dict:
    """ "My values": per value the tile with the main number and rating (health.assess, the same on every page,
    ADR-0071) and the series of its small chart; the values at a glance, then by area. For the API."""
    ensure_subject(request.user.subject_id)
    concepts = catalogue()
    since = timezone.localdate() - timedelta(days=SERIES_DAYS)
    daily, counts = _window(request.user.subject_id, concepts, since)
    tiles, data = {}, {}
    from core.contributions import normal_ranges

    from .assess import assess, rated, sentence

    normal = normal_ranges(request.user.subject_id) if daily else {}
    today = timezone.localdate()
    for code, days in daily.items():
        concept = concepts[code]
        if area_of(concept) == "environment":
            continue  # the weather is no value of the person; it only helps the analyses (request, 2026-12-08
        last = max(days)
        value, source = days[last]
        # ADR-0071: the same main number and rating as on the start page and the analysis page
        found = (
            None
            if code in EVENT_VALUES or area_of(concept) == "lab"
            else assess(concept, days, normal.get(code), today, rated(code, request.user.subject_id))
        )
        tiles[code] = {
            "code": code,
            "concept": concept,
            "short": short_name(concept),
            "area": area_of(concept),
            "value": fmt(value, concept),
            "a": found,
            "aria": sentence(concept, found) if found else "",
            "day": last,
            "source": source_label(source),
            "source_key": source,
            "count": counts.get(code, len(days)),
        }
        data[code] = {
            **chart_units(concept),
            "decimals": concept.decimals,
            "sparse": area_of(concept) == "lab",
            # ADR-0060: few levels a day as dots; own ratings of the psyche in softer words
            "events": code in EVENT_VALUES,
            "soft": bool({"mind", "mind_urges"} & set(concept.domains or [])),
            # ADR-0071: today's amount that is still growing is not drawn as a drop
            "series": [
                [d.isoformat(), round(v, concept.decimals + 1)]
                for d, (v, _s) in sorted(days.items())
                if d >= since and not (found and found["so_far"] and d == today)
            ],
        }
    from .marks import mark, own_flags

    def origin(t):  # the value the tile shows: the rated one if there is a rating
        a = t["a"] or {}
        return (
            (a["source_key"], a["source_day"])
            if a.get("value") and a.get("source_key")
            else (t["source_key"], t["day"])
        )

    flags = own_flags(
        request.user.subject_id, [(c, origin(t)[1]) for c, t in tiles.items() if origin(t)[0] == "kindly"]
    )
    for c, t in tiles.items():
        source, day = origin(t)
        document, ai = flags.get((c, day), (False, False))
        t["mark"] = mark(source, document=document, ai=ai)
    key = [tiles[c] for c in KEY_VALUES if c in tiles]
    from health.domains import SHORT

    areas = []
    for area in sorted(
        {t["area"] for t in tiles.values()}, key=lambda a: (AREA_ORDER.index(a) if a in AREA_ORDER else 99, a)
    ):
        # ADR-0060: the values at a glance are not repeated below
        rows = sorted(
            (t for t in tiles.values() if t["area"] == area and t["code"] not in KEY_VALUES),
            key=lambda t: t["concept"].name,
        )
        if rows:
            areas.append(
                {
                    "key": area,
                    "name": SHORT.get(area, DOMAINS.get(area, area)),
                    "description": DOMAINS.get(area, area),
                    "tiles": rows,
                }
            )
    trainings = Episode.objects.filter(subject_id=request.user.subject_id, kind_id=TRAINING).count()
    chips = [
        {"key": a, "name": SHORT.get(a, DOMAINS.get(a, a)), "description": DOMAINS.get(a, a)}
        for a in sorted(
            {t["area"] for t in tiles.values()}, key=lambda a: (AREA_ORDER.index(a) if a in AREA_ORDER else 99, a)
        )
    ]
    return {"areas": areas, "chips": chips, "key": key, "trainings": trainings, "series": data}


MONTH_VALUES = 6  # at most this many values per day, so a day stays readable


def _month_of(text: str):
    """``2026-11`` -> the first of that month; anything else: this month."""
    today = timezone.localdate()
    try:
        first = datetime.strptime(text or "", "%Y-%m").date()
    except ValueError:
        return today.replace(day=1)
    return min(first, today.replace(day=1)) if first.year >= 2000 else today.replace(day=1)


# --- The value axes of the charts (ADR-0120) ------------------------------------------------------------

AXIS_KEYS = 500  # far more than anyone sets; a limit so the row stays small
AXIS_DIVISIONS = {"coarse", "fine", "finer"}


def clean_axis(setting) -> dict:
    """Only what an axis needs: finite numbers for the ends, a known word for the grid lines."""
    import math

    if not isinstance(setting, dict):
        return {}
    kept = {}
    for key in ("low", "high"):
        v = setting.get(key)
        if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and abs(v) < 1e9:
            kept[key] = float(v)
    if setting.get("div") in AXIS_DIVISIONS:
        kept["div"] = setting["div"]
    return kept


def axes_of(subject_id) -> dict:
    return ChartAxes.objects.filter(subject_id=subject_id).values_list("axes", flat=True).first() or {}


@login_required
@require_POST
def chart_axes(request):
    """Keep the axis of one or more values (chartkit.axisControl): {"axes": {key: {low, high, div}}};
    an empty setting means "as kindly chooses" again."""
    import json

    from django.http import HttpResponseBadRequest, JsonResponse

    try:
        body = json.loads(request.body or b"{}")
    except ValueError:
        return HttpResponseBadRequest()
    changed = body.get("axes") if isinstance(body, dict) else None
    if not isinstance(changed, dict) or len(changed) > 50:
        return HttpResponseBadRequest()
    ensure_subject(request.user.subject_id)
    with transaction.atomic(using=DATABASE):
        row, _created = ChartAxes.objects.select_for_update().get_or_create(subject_id=request.user.subject_id)
        axes = dict(row.axes or {})
        for key, setting in changed.items():
            if not isinstance(key, str) or not key or len(key) > 120:
                return HttpResponseBadRequest()
            kept = clean_axis(setting)
            if kept:
                axes[key] = kept
            else:
                axes.pop(key, None)
        if len(axes) > AXIS_KEYS:
            return HttpResponseBadRequest()
        row.axes = axes
        row.save(update_fields=["axes", "updated_at"])
    return JsonResponse({"axes": axes})


@login_required
@require_POST
def training_feel(request):
    """The answer to "How do you feel today?" of the card "What could do you good today" (Zielgruppen Z4)."""
    from .readiness import FEELINGS, save_feeling

    ensure_subject(request.user.subject_id)
    try:
        value = int(request.POST.get("feel", ""))
    except ValueError:
        value = -1
    if value in FEELINGS:
        save_feeling(request, value)
    back = request.POST.get("next") or "/"
    return redirect(back if back.startswith("/") and not back.startswith("//") else "/")


def choose_month_values(request, codes) -> list[str]:
    """The values the month calendar shows, kept in the account so they hold on every device; at most
    MONTH_VALUES, only known ones. For the API."""
    concepts = catalogue()
    chosen = [c for c in dict.fromkeys(codes) if c in concepts][:MONTH_VALUES]
    MonthView.objects.update_or_create(subject_id=request.user.subject_id, defaults={"codes": chosen})
    return chosen


def month_calendar(request, month_text: str) -> dict:
    """A month as a calendar (ADR-0028): per day the chosen values, per week their average per day. Inspired by
    the calendar of intervals.icu, with every value named in the cell instead of abbreviations or colours.
    ``month_text``: "2026-11"; anything else is this month. For the API."""
    concepts = catalogue()
    first = _month_of(month_text)
    start = first - timedelta(days=first.weekday())  # Monday of the first week
    last = (first + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    end = last + timedelta(days=6 - last.weekday())  # Sunday of the last week
    rows = Observation.objects.filter(subject_id=request.user.subject_id, day__gte=start, day__lte=end)
    from .series import per_day

    data = {
        code: days
        for code, days in per_day(
            rows.values("concept_id", "day", "value", "source", "provenance"), prefer=priority.for_concepts(concepts)
        ).items()
        if code in concepts and concepts[code].kind == "quantity" and area_of(concepts[code]) != "lab"
    }
    saved = MonthView.objects.filter(subject_id=request.user.subject_id).values_list("codes", flat=True).first()
    chosen = [c for c in (saved or []) if c in concepts][:MONTH_VALUES]
    if not chosen:
        chosen = [c for c in KEY_VALUES if c in data][:5]
    shown = [c for c in chosen if c in data]
    available = sorted(set(data) | set(chosen), key=lambda c: concepts[c].name)

    def cell(code, value):
        concept = concepts[code]
        from .units import DURATION_UNITS, is_duration

        if is_duration(concept.unit, concept.code):  # narrow cells: 6:04 h, and minutes under an hour as minutes
            minutes = round(value * DURATION_UNITS[concept.unit])
            if minutes < 60:
                return {"name": short_name(concept), "full": concept.name, "value": str(minutes), "unit": "min"}
            return {
                "name": short_name(concept),
                "full": concept.name,
                "value": f"{minutes // 60}:{minutes % 60:02d}",
                "unit": "h",
            }
        return {
            "name": short_name(concept),
            "full": concept.name,
            "value": fmt(value, concept),
            "unit": shown_unit(concept.unit, concept.code),
        }

    today = timezone.localdate()
    weeks, day = [], start
    while day <= end:
        days = []
        for offset in range(7):
            d = day + timedelta(days=offset)
            values = [cell(c, data[c][d][0]) for c in shown if d in data[c]] if d <= today else []
            days.append(
                {"day": d, "inside": d.month == first.month, "today": d == today, "future": d > today, "values": values}
            )
        week = []
        for c in shown:
            numbers = [data[c][d["day"]][0] for d in days if d["day"] in data[c]]
            if numbers:
                week.append({**cell(c, sum(numbers) / len(numbers)), "count": len(numbers)})
        counts = {v["count"] for v in week}
        weeks.append(
            {
                "number": day.isocalendar()[1],
                "days": days,
                "average": week,
                "cover": counts.pop() if len(counts) == 1 else None,
            }
        )  # said once if the same for all
        day += timedelta(days=7)
    previous = (first - timedelta(days=1)).replace(day=1)
    following = (last + timedelta(days=1)) if last < today.replace(day=1) else None
    return {
        "first": first,
        "weeks": weeks,
        "previous": previous,
        "following": following,
        "weekdays": [start + timedelta(days=i) for i in range(7)],
        "available": [{"code": c, "name": concepts[c].name, "checked": c in chosen} for c in available],
        "shown": bool(shown),
        "missing": [concepts[c].name for c in chosen if c not in data],
        "max_values": MONTH_VALUES,
        "this_month": first == today.replace(day=1),
    }


def order_sources(request, area: str, source: str, move: str) -> bool:
    """Moves a source up or down in an area, or puts the area back to the basic rule ("reset"); False when the
    area has no two sources to order. The analyses are computed again soon after. For the API (health/api.py)."""
    from .models import SourcePriority

    current = priority.overlaps(catalogue())
    if area not in current:
        return False
    order = dict(priority.stored())
    if move == "reset":
        order.pop(area, None)
    elif source in current[area] and move in ("up", "down"):
        sources = list(current[area])
        i = sources.index(source)
        j = i - 1 if move == "up" else i + 1
        if 0 <= j < len(sources):
            sources[i], sources[j] = sources[j], sources[i]
        order[area] = sources
    SourcePriority.objects.update_or_create(subject_id=request.user.subject_id, defaults={"order": order})
    signals.changed(request.user.subject_id, by_person=True)
    messages.success(
        request, _("Saved. Your values and analyses are computed again with this order in the next minutes.")
    )
    return True


def source_areas() -> list[dict]:
    """Which source counts first per area when several deliver the same value (ADR-0030, health/priority.py)."""
    from .models import Provenance

    current = priority.overlaps(catalogue())
    kinds, chosen_order = priority.kinds(), priority.stored()
    names = dict(Provenance.choices)
    areas = []
    for area, sources in sorted(
        current.items(), key=lambda a: (AREA_ORDER.index(a[0]) if a[0] in AREA_ORDER else 99, a[0])
    ):
        areas.append(
            {
                "key": area,
                "name": str(DOMAINS.get(area, area)),
                "own": area in chosen_order,
                "sources": [
                    {"key": s, "label": source_label(s), "kind": str(names.get(kinds.get(s, ""), ""))} for s in sources
                ],
                "against": [
                    {
                        "first": source_label(a),
                        "first_kind": str(names.get(kinds.get(a, ""), "")),
                        "second": source_label(b),
                        "second_kind": str(names.get(kinds.get(b, ""), "")),
                    }
                    for a, b in priority.against_basic_rule(sources, kinds)
                ],
            }
        )
    return areas


def value_history(request, code) -> dict | None:
    """One value: every day with the source that counts and what the other sources say, a summary in numbers as
    people read them, and the data of the large chart. None when the person has no such value. For the API."""
    from .series import ADDITIVE

    concept = Concept.objects.filter(code=code).first()
    observations = (
        list(Observation.objects.filter(subject_id=request.user.subject_id, concept=concept).order_by("-day"))
        if concept
        else []
    )
    if not observations:
        return None
    daily = _daily(request.user.subject_id, {concept.code: concept}, codes=[concept.code]).get(concept.code, {})
    by_source: dict = defaultdict(lambda: defaultdict(list))
    for o in observations:
        by_source[o.day][o.source].append(o)
    provenance = {o.source: o.get_provenance_display() for o in observations}
    rows = []
    for day in sorted(daily, reverse=True)[:HISTORY_DAYS]:
        value, source = daily[day]
        others = []
        for other, items in sorted(by_source[day].items()):
            if other == source:
                continue
            total = sum(o.value for o in items)
            others.append(
                (source_label(other), fmt(total if concept.code in ADDITIVE else total / len(items), concept))
            )
        rows.append(
            {
                "day": day,
                "value": fmt(value, concept),
                "source": source_label(source),
                "source_key": source,
                "provenance": provenance.get(source, ""),
                "others": others,
            }
        )
    from .marks import mark, own_flags

    flags = own_flags(request.user.subject_id, [(concept.code, r["day"]) for r in rows if r["source_key"] == "kindly"])
    for r in rows:
        document, ai = flags.get((concept.code, r["day"]), (False, False))
        r["mark"] = mark(r["source_key"], document=document, ai=ai)
    lab = concept.entry_group == "lab" or "lab" in (concept.domains or [])
    latest_detail = next(
        (
            o.detail
            for o in observations
            if o.detail.get("reference_low") is not None or o.detail.get("reference_high") is not None
        ),
        None,
    )
    data = {
        **chart_units(concept),
        "decimals": concept.decimals,
        "sparse": lab or len(daily) < 10,
        "series": [[d.isoformat(), round(v, concept.decimals + 1)] for d, (v, _s) in sorted(daily.items())],
        "reference": [latest_detail.get("reference_low"), latest_detail.get("reference_high")]
        if latest_detail
        else None,
        # scores have their scale as the axis (0-3, 0-27), not a stretch around one value (DR-15)
        "scale": [concept.plausible_min, concept.plausible_max]
        if concept.unit == "{score}" and concept.plausible_min is not None and concept.plausible_max is not None
        else None,
    }
    values = [v for v, _s in daily.values()]
    # durations as "6 h 20 min", never as 6,33 (UXP-08)
    shown = lambda v: fmt(v, concept)  # noqa: E731
    summary = {
        "count": len(daily),
        "first": min(daily),
        "last": max(daily),
        "low": shown(min(values)),
        "high": shown(max(values)),
    }
    # the last two weeks at a glance (UXP-08): "In the last 14 days on average 6 h 20 min (5 h 2 min – 7 h 40 min)"
    since = timezone.localdate() - timedelta(days=14)
    recent = [v for d, (v, _s) in daily.items() if d > since]
    if len(recent) >= 3:
        summary["recent"] = {
            "n": len(recent),
            "mean": shown(sum(recent) / len(recent)),
            "low": shown(min(recent)),
            "high": shown(max(recent)),
        }
    from .about import about

    return {
        "concept": concept,
        "about": about(concept.code, request.user.subject_id),
        "rows": rows,
        "series": data,
        "summary": summary,
    }


def _value_page():
    from core import spa

    return spa.shell("value", gettext_lazy("My values"), charts=True, value_chart=True)


_VALUE_PAGE = _value_page()


@login_required
def concept_history(request, code):
    """The page of one value is the app's (ADR-0162); an address without values of the person stays a 404."""
    if not Observation.objects.filter(subject_id=request.user.subject_id, concept_id=code).exists():
        raise Http404
    return _VALUE_PAGE(request, code)


concept_history.spa_frame = "value"  # type: ignore[attr-defined]  # an address of the app (core.spa.routes)


# --- Linked episodes (ADR-0016) -------------------------------------------------------------------


def _hours(duration: timedelta) -> str:
    minutes = round(duration.total_seconds() / 60)
    return f"{minutes // 60}:{minutes % 60:02d} h"


def _linked(request, kind, days: int):
    """The person's groups of one kind, with their chosen method."""
    since = timezone.localdate() - timedelta(days=days)
    episodes = list(
        Episode.objects.filter(
            subject_id=request.user.subject_id, kind_id__in=kind.episode_kinds, day__gte=since
        ).prefetch_related("observations")
    )
    choice = LinkingChoice.objects.filter(subject_id=request.user.subject_id, kind=kind.key).first()
    decisions = [
        (link.first_id, link.second_id, link.decision)
        for link in EpisodeLink.objects.filter(subject_id=request.user.subject_id, kind=kind.key)
    ]
    method, params = chosen(kind, choice)
    return resolve(kind, episodes, choice, decisions), method, params


def _members(group):
    """One entry per raw record (a CPAP day can give several intervals)."""
    by_record: dict = {}
    for e in group.episodes:
        by_record.setdefault(e.raw_record_id, []).append(e)
    members = []
    for record, episodes in by_record.items():
        starts = [e.start for e in episodes if e.start]
        ends = [e.end for e in episodes if e.end]
        members.append(
            {
                "record": record,
                "source": source_label(episodes[0].source),
                "start": min(starts) if starts else None,
                "end": max(ends) if ends else None,
            }
        )
    return sorted(members, key=lambda m: (m["start"].timestamp() if m["start"] else 0, m["record"]))


# How far apart two groups may be for the offer "one and the same" (Ben,
# 2026-12-04: joining is rare and must say what it does): a night recorded in
# two pieces, a training paused and started again.
JOIN_GAP = {"sleep": timedelta(hours=4), "training": timedelta(hours=2)}


def _join_offers(kind, groups, rows) -> None:
    """Each row gets ``join_with``: the group just before it, when it ended
    shortly before this one began, so the person can say "that is one night"
    without ticking boxes across days."""
    order = sorted(range(len(groups)), key=lambda i: groups[i].start.timestamp() if groups[i].start else 0)
    for before, after in zip(order, order[1:]):
        first, second = groups[before], groups[after]
        if first.end and second.start and timedelta(0) <= second.start - first.end <= JOIN_GAP[kind.key]:
            rows[after]["join_with"] = {
                "records": first.records,
                "start": first.start,
                "end": first.end,
                "day": first.day,
            }


def _kind_or_404(request):
    kind = KINDS.get(request.POST.get("kind", ""))
    if kind is None:
        raise Http404
    return kind


def _own_records(request, kind, ids) -> set[int]:
    """Only raw records of the person's own episodes of this kind."""
    try:
        wanted = {int(i) for i in ids}
    except ValueError:
        raise Http404 from None
    return set(
        Episode.objects.filter(
            subject_id=request.user.subject_id, kind_id__in=kind.episode_kinds, raw_record_id__in=wanted
        ).values_list("raw_record_id", flat=True)
    )


def _decide(request, kind, a: int, b: int, decision: str) -> None:
    first, second = sorted((a, b))
    # One statement (INSERT … ON CONFLICT): two clicks at once end in one row, not
    # in an error (DA-22). Only the decision column may change (grants_data.sql).
    EpisodeLink.objects.bulk_create(
        [
            EpisodeLink(
                subject_id=request.user.subject_id, kind=kind.key, first_id=first, second_id=second, decision=decision
            )
        ],
        update_conflicts=True,
        unique_fields=["first", "second"],
        update_fields=["decision"],
    )


PAGES = {"sleep": "health:nights", "training": "health:trainings"}


def separate_record(request, kind, record: int, members) -> bool:
    """Takes one recording out of its group; False when it is not the person's own. Shared by the pages and the API."""
    own = _own_records(request, kind, [record, *members])
    if record not in own:
        return False
    with transaction.atomic(using=DATABASE):
        for other in own - {record}:
            _decide(request, kind, record, other, REJECTED)
    return True


@login_required
@require_POST
def separate(request):
    """The person takes one recording out of its group."""
    kind = _kind_or_404(request)
    record = request.POST.get("record", "")
    if not record.isdigit() or not separate_record(request, kind, int(record), request.POST.getlist("member")):
        raise Http404
    messages.success(request, _("The recording is shown on its own from now on."))
    return redirect(PAGES[kind.key])


MAX_JOIN_GROUPS = 10


def join_groups(request, kind, chosen_groups) -> bool:
    """The chosen groups (lists of raw record ids) count as one from now on; False when fewer than two are the
    person's own. Shared by the pages and the API."""
    groups = [_own_records(request, kind, g) for g in chosen_groups[:MAX_JOIN_GROUPS] if g]
    groups = [g for g in groups if g]
    if len(groups) < 2:
        return False
    with transaction.atomic(using=DATABASE):
        for i, first in enumerate(groups):
            for second in groups[i + 1 :]:
                for a in first:
                    for b in second:
                        if a != b:
                            _decide(request, kind, a, b, JOINED)
    return True


@login_required
@require_POST
def join(request):
    """The person says that the chosen groups belong together."""
    kind = _kind_or_404(request)
    if not join_groups(request, kind, [g.split(",") for g in request.POST.getlist("group") if g]):
        messages.error(request, _("Choose at least two entries to join."))
        return redirect(PAGES[kind.key])
    messages.success(request, _("Shown as one from now on. You can take a recording out again under “Correct”."))
    return redirect(PAGES[kind.key])


def choose_linking(request, kind_key: str, method_key: str, values: dict) -> bool | None:
    """The method that links the episodes of one kind (ADR-0016), with its parameters; None when kind or method
    do not exist, False when a parameter is out of range (said in the messages). For the API."""
    kind = KINDS.get(kind_key)
    method = METHODS.get(method_key)
    if kind is None or method is None or method.key not in kind.methods:
        return None
    params, errors = {}, []
    for p in method.params:
        raw = str(values.get(p.name, ""))
        if not raw.strip().isdigit() or not p.minimum <= int(raw) <= p.maximum:
            errors.append(
                _("%(name)s must be a whole number from %(low)s to %(high)s.")
                % {"name": p.label, "low": p.minimum, "high": p.maximum}
            )
        else:
            params[p.name] = int(raw)
    for error in errors:
        messages.error(request, error)
    if errors:
        return False
    LinkingChoice.objects.update_or_create(
        subject_id=request.user.subject_id, kind=kind.key, defaults={"method": method.key, "params": params}
    )
    messages.success(request, _("Saved. The pages use the new method from now on."))
    return True


def linking_sections(subject_id) -> list[dict]:
    sections = []
    for kind in KINDS.values():
        choice = LinkingChoice.objects.filter(subject_id=subject_id, kind=kind.key).first()
        current, params = chosen(kind, choice)
        options = []
        for key in kind.methods:
            m = METHODS[key]
            options.append(
                {
                    "key": m.key,
                    "name": str(m.name),
                    "description": str(m.description),
                    "version": m.version,
                    "reference": m.reference or "",
                    "selected": m is current,
                    "params": [
                        {
                            "name": p.name,
                            "label": str(p.label),
                            "unit": str(p.unit),
                            "minimum": p.minimum,
                            "maximum": p.maximum,
                            "value": params.get(p.name, kind.defaults[p.name])
                            if m is current
                            else kind.defaults[p.name],
                        }
                        for p in m.params
                    ],
                }
            )
        sections.append({"kind": kind.key, "label": str(kind.label), "default": kind.methods[0], "options": options})
    return sections


# --- Laboratory values ----------------------------------------------------------------------------


OWN_LAB = "own"  # a value that is not in the catalogue, entered once (request, 2026-12-17
MOST_LAB_NOTE = 1000


class LabForm(forms.Form):
    value = forms.DecimalField(label=gettext_lazy("Value"), max_digits=12, decimal_places=4, localize=True)
    unit = forms.ChoiceField(label=gettext_lazy("Unit"))
    sampled_on = forms.DateField(
        label=gettext_lazy("Date of the blood sample"),
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )
    sampled_time = forms.TimeField(
        label=gettext_lazy("Time (if known)"), required=False, widget=forms.TimeInput(attrs={"type": "time"})
    )
    reference_low = forms.DecimalField(
        label=gettext_lazy("Reference range from"), required=False, max_digits=12, decimal_places=4, localize=True
    )
    reference_high = forms.DecimalField(
        label=gettext_lazy("Reference range to"), required=False, max_digits=12, decimal_places=4, localize=True
    )
    lab = forms.CharField(label=gettext_lazy("Laboratory or practice (optional)"), required=False, max_length=100)
    # request, 2026-12-17: a comment to each value (e.g. the laboratory's note on the range), and values that are not
    # in the catalogue, entered once with a name and unit of their own
    note = forms.CharField(label=gettext_lazy("Comment (optional)"), required=False, max_length=MOST_LAB_NOTE)
    name = forms.CharField(label=gettext_lazy("Name of the value"), required=False, max_length=80)

    def __init__(self, *args, concept: Concept, **kwargs):
        super().__init__(*args, **kwargs)
        self.concept = concept
        if concept.code == OWN_LAB:
            self.fields["unit"] = forms.CharField(label=gettext_lazy("Unit"), required=False, max_length=20)
            self.fields["name"].required = True
            return
        units = [concept.unit, *concept.alt_units]
        self.fields["unit"].choices = [(u, unit_label(u) or "–") for u in units]
        self.fields["unit"].initial = concept.unit

    def clean(self):
        data = super().clean()
        if "value" in data and "unit" in data:
            canonical = self.concept.to_canonical(float(data["value"]), data["unit"])
            if not self.concept.plausible(canonical):
                self.add_error(
                    "value",
                    _("This value is outside what is plausible for %(name)s. Please check value and unit.")
                    % {"name": self.concept.name},
                )
        low, high = data.get("reference_low"), data.get("reference_high")
        if low is not None and high is not None and low > high:
            self.add_error("reference_high", _("The upper end of the range must not be below the lower end."))
        if data.get("sampled_on") and data["sampled_on"] > timezone.localdate():
            self.add_error("sampled_on", _("The date lies in the future."))
        return data


def _lab_payload(concept: Concept, data: dict) -> dict:
    time = data.get("sampled_time")
    own = {"name": " ".join(data.get("name", "").split())} if concept.code == OWN_LAB else {}
    return {
        **own,
        "note": data.get("note", "").strip(),
        "concept": concept.code,
        "value": float(data["value"]),
        "unit": data["unit"],
        "sampled_at": f"{data['sampled_on'].isoformat()}T{(time.strftime('%H:%M') if time else '00:00')}",
        "time_known": bool(time),
        "tz": timezone.get_current_timezone_name(),
        "reference_low": float(data["reference_low"]) if data.get("reference_low") is not None else None,
        "reference_high": float(data["reference_high"]) if data.get("reference_high") is not None else None,
        "lab": data.get("lab", ""),
    }


def _save_lab(request, payload: dict, replaces: RawRecord | None = None) -> RawRecord:
    """Store an entry as a raw record of the source "kindly" and translate it
    right away. A change is a new record replacing the old one: the web
    process may add and delete own entries but never rewrite raw data."""
    now = timezone.now()
    local = datetime.fromisoformat(payload["sampled_at"])
    with transaction.atomic(using=DATABASE):
        record = RawRecord.objects.create(
            subject_id=request.user.subject_id,
            source=SOURCE,
            external_account_id=ACCOUNT,
            data_type=LAB_RESULT,
            source_key=str(uuid.uuid4()),
            payload=payload,
            payload_sha256=payload_hash(payload),
            occurred_at=timezone.make_aware(local, timezone.get_current_timezone()),
            occurred_tz=payload["tz"],
            first_seen_at=replaces.first_seen_at if replaces else now,
            last_seen_at=now,
        )
        map_pending(RawRecord.objects.filter(pk=record.pk))
        if replaces is not None:
            replaces.delete()
    return record


def _own_lab_records(request):
    return RawRecord.objects.filter(
        subject_id=request.user.subject_id, source=SOURCE, data_type=LAB_RESULT, deleted_at__isnull=True
    )


def _bounds(low, high) -> str:
    if low is None:  # one-sided ranges as lab reports print them: "< 60", "> 40"
        return f"< {as_entered(high)}"
    if high is None:
        return f"> {as_entered(low)}"
    return f"{as_entered(low)} – {as_entered(high)}"


def _reference(payload: dict) -> str:
    low, high = payload.get("reference_low"), payload.get("reference_high")
    if low is None and high is None:
        return ""
    return f"{_bounds(low, high)} {unit_label(payload.get('unit'))}".strip()


def lab_rows(request) -> list[dict]:
    """The person's own laboratory values, newest first, as entered; for the API."""
    concepts = catalogue()
    rows = []
    observations = {
        o.raw_record_id: o for o in Observation.objects.filter(subject_id=request.user.subject_id, source=SOURCE)
    }
    for record in _own_lab_records(request).order_by("-occurred_at"):
        concept = concepts.get(record.payload.get("concept"))
        o = observations.get(record.pk)
        if record.payload.get("concept") == OWN_LAB:
            rows.append(_own_lab_row(record))
            continue
        if concept is None:
            continue
        flag = ""
        if o is not None:
            if o.detail.get("reference_low") is not None and o.value < o.detail["reference_low"]:
                flag = "low"
            elif o.detail.get("reference_high") is not None and o.value > o.detail["reference_high"]:
                flag = "high"
        rows.append(
            {
                "id": record.pk,
                "day": timezone.localtime(record.occurred_at).date(),
                "name": concept.name,
                "history": reverse("health:concept", args=[concept.code]),
                "flag": flag,
                "entered": f"{as_entered(record.payload.get('value'))} {unit_label(record.payload.get('unit'))}".strip(),
                "reference": _reference(record.payload),
                "edit": reverse("health:lab_edit", args=[record.pk]),
                "note": str(record.payload.get("note") or ""),
            }
        )
    return rows


def _own_lab_row(record) -> dict:
    """A value entered once with a name of its own: no history page, its flag against its own range."""
    p = record.payload
    value, low, high = p.get("value"), p.get("reference_low"), p.get("reference_high")
    flag = ""
    if value is not None and low is not None and value < low:
        flag = "low"
    elif value is not None and high is not None and value > high:
        flag = "high"
    return {
        "id": record.pk,
        "day": timezone.localtime(record.occurred_at).date(),
        "name": str(p.get("name") or ""),
        "history": "",
        "flag": flag,
        "entered": f"{as_entered(value)} {p.get('unit') or ''}".strip(),
        "reference": f"{_bounds(low, high)} {p.get('unit') or ''}".strip() if (low, high) != (None, None) else "",
        "edit": reverse("health:lab_edit", args=[record.pk]),
        "note": str(p.get("note") or ""),
    }


def drop_lab(request, pk) -> bool:
    """Deletes one of the person's own laboratory values; False when it is not theirs."""
    record = _own_lab_records(request).filter(pk=pk).first()
    if record is None:
        return False
    record.delete()  # its observation goes with it (database cascade)
    messages.success(request, _("The value has been deleted."))
    return True


# The laboratory values in the groups of a report, the common ones first (design review 2026-12-08, DR-08)
LAB_GROUPS = (
    (_("Blood sugar"), ("loinc:4548-4", "loinc:1558-6", "loinc:2345-7")),
    (
        _("Blood fats"),
        (
            "loinc:2093-3",
            "loinc:2085-9",
            "loinc:13457-7",
            "loinc:2089-1",
            "loinc:2571-8",
            "loinc:43396-1",
            "loinc:11054-4",
        ),
    ),
    (_("Blood count"), ("loinc:718-7", "loinc:6690-2", "loinc:777-3")),
    (_("Kidneys"), ("kindly:lab.gfr_other", "loinc:2160-0", "loinc:3084-1", "loinc:2823-3", "loinc:2951-2")),
    (_("Liver"), ("loinc:1742-6", "loinc:1920-8", "loinc:2324-2", "loinc:6768-6")),
    (_("Thyroid"), ("loinc:3016-3",)),
    (
        _("Iron, vitamins and inflammation"),
        ("loinc:2276-4", "loinc:2498-4", "loinc:62292-8", "loinc:2132-9", "loinc:1988-5"),
    ),
    (
        _("Proteins"),
        ("loinc:2885-2", "loinc:13980-8", "loinc:13978-2", "loinc:13981-6", "loinc:13982-4", "loinc:13983-2"),
    ),
)


def _lab_groups(concepts):
    by_code = {c.code: c for c in concepts}
    groups, placed = [], set()
    for name, codes in LAB_GROUPS:
        items = [by_code[c] for c in codes if c in by_code]
        placed |= {c.code for c in items}
        if items:
            groups.append({"name": name, "concepts": items})
    rest = sorted((c for code, c in by_code.items() if code not in placed), key=lambda c: str(c.name))
    if rest:
        groups.append({"name": _("Further values"), "concepts": rest})
    return groups


def lab_choices() -> list[dict]:
    """The laboratory values that can be entered, in the groups of a report; for the API."""
    return [
        {
            "name": str(g["name"]),
            "concepts": [{"code": c.code, "name": c.name, "unit": unit_label(c.unit)} for c in g["concepts"]],
        }
        for g in _lab_groups(Concept.objects.filter(entry_group="lab"))
    ]


class _OwnLab:
    """The "concept" of a value entered once with a name and unit of its own (request, 2026-12-17: kept as entered,
    without a history of its own and not converted."""

    code = OWN_LAB
    unit = ""
    alt_units: list = []
    decimals = 2

    @property
    def name(self):
        return _("Another value")

    def to_canonical(self, value, unit):
        return value

    def plausible(self, value) -> bool:
        return True


def _lab_concept(request, code: str | None = None, pk: int | None = None):
    """(concept, record) of a new value by its code or of one of the person's own values by its id."""
    if pk is not None:
        record = _own_lab_records(request).filter(pk=pk).first()
        if record is not None and record.payload.get("concept") == OWN_LAB:
            return _OwnLab(), record
        concept = Concept.objects.filter(code=record.payload.get("concept")).first() if record else None
        return concept, record
    if code == OWN_LAB:
        return _OwnLab(), None
    return (Concept.objects.filter(code=code, entry_group="lab").first() if code else None), None


def lab_form(request, code: str | None = None, pk: int | None = None) -> dict | None:
    """What the form of one laboratory value starts with: the units to choose from and, for a value that is
    changed, what was entered. None when there is no such value to enter or to change. For the API."""
    concept, record = _lab_concept(request, code, pk)
    if concept is None:
        return None
    p = record.payload if record else {}
    text = lambda v: as_entered(v) if v is not None else ""  # noqa: E731
    own = concept.code == OWN_LAB
    return {
        "code": concept.code,
        "name": concept.name,
        "own": own,
        "units": []
        if own
        else [{"value": u, "label": unit_label(u) or "–"} for u in [concept.unit, *concept.alt_units]],
        "stored_as": unit_label(concept.unit) if concept.alt_units else "",
        "changing": record is not None,
        "values": {
            "value": text(p.get("value")),
            "unit": p.get("unit") or concept.unit,
            "sampled_on": p["sampled_at"][:10] if p.get("sampled_at") else timezone.localdate().isoformat(),
            "sampled_time": p["sampled_at"][11:16] if p.get("time_known") else "",
            "reference_low": text(p.get("reference_low")),
            "reference_high": text(p.get("reference_high")),
            "lab": p.get("lab", ""),
            "note": p.get("note", ""),
            "name": p.get("name", ""),
        },
    }


def save_lab(request, data, code: str | None = None, pk: int | None = None) -> dict | None:
    """Stores a laboratory value from ``data`` (the form's fields), new or in place of one of the person's own:
    {} when stored (said in the messages), {field: [what is wrong]} when not, None when there is no such value.
    For the pages' forms and the API."""
    concept, record = _lab_concept(request, code, pk)
    if concept is None:
        return None
    form = LabForm(data, concept=concept)
    if not form.is_valid():
        return {
            ("" if field == "__all__" else field): [str(e) for e in errors] for field, errors in form.errors.items()
        }
    ensure_subject(request.user.subject_id)
    _save_lab(request, _lab_payload(concept, form.cleaned_data), replaces=record)
    messages.success(request, _("The value has been changed.") if record else _("The value has been saved."))
    return {}


def _lab_pages():
    from core import spa

    return spa.shell("lab", gettext_lazy("Laboratory values"))


_LAB_PAGE = _lab_pages()


def _posted_lab(request, target: str, code=None, pk=None):
    """A form posted to the page's address, as pages that have not moved do: stored the same way; what is wrong
    with it is said as a message."""
    errors = save_lab(request, request.POST, code=code, pk=pk)
    if errors is None:
        raise Http404
    if not errors:
        return redirect("health:lab")
    for found in errors.values():
        for text in found:
            messages.error(request, text)
    return redirect(target)


@login_required
def lab_new(request):
    """Entering a laboratory value is a page of the app (ADR-0162): first which value, then its form."""
    if request.method == "POST":
        code = request.GET.get("concept") or request.POST.get("concept")
        return _posted_lab(request, request.get_full_path(), code=code)
    return _LAB_PAGE(request)


@login_required
def lab_edit(request, pk):
    if not _own_lab_records(request).filter(pk=pk).exists():
        raise Http404
    if request.method == "POST":
        return _posted_lab(request, request.path, pk=pk)
    return _LAB_PAGE(request, pk)


lab_new.spa_frame = "lab"  # type: ignore[attr-defined]  # addresses of the app (core.spa.routes)
lab_edit.spa_frame = "lab"  # type: ignore[attr-defined]


@login_required
@require_POST
def lab_delete(request, pk):
    if not drop_lab(request, pk):
        raise Http404
    return redirect("health:lab")


# --- Manual entries (ADR-0039, ADR-0040) ---------------------------------------------------------

ENTRY_LIST = 30


def _number_field(concept: Concept) -> forms.DecimalField:
    unit = unit_label(concept.unit)
    return forms.DecimalField(
        label=f"{concept.name} ({unit})" if unit else concept.name,
        required=False,
        max_digits=10,
        decimal_places=3,
        localize=True,
    )


class _When(forms.Form):
    day = forms.DateField(label=gettext_lazy("Date"), widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))
    time = forms.TimeField(
        label=gettext_lazy("Time (optional)"), required=False, widget=forms.TimeInput(attrs={"type": "time"})
    )

    def clean_day(self):
        day = self.cleaned_data["day"]
        if day > timezone.localdate():
            raise forms.ValidationError(_("The date lies in the future."))
        return day

    def moment(self) -> datetime:
        day, at = self.cleaned_data["day"], self.cleaned_data.get("time")
        if at is None:
            now = timezone.localtime()
            at = (
                now.time().replace(second=0, microsecond=0)
                if day == now.date()
                else datetime.min.time().replace(hour=8)
            )
        return datetime.combine(day, at)


class EntryForm(_When):
    """The values of one area, each optional; at least one is needed."""

    def __init__(self, *args, concepts: list, **kwargs):
        super().__init__(*args, **kwargs)
        self.concepts = {c.code: c for c in concepts}
        for concept in concepts:
            self.fields[concept.code] = _number_field(concept)

    def values_of(self, codes) -> list:
        return [self[code] for code in codes if code in self.fields]

    def clean(self):
        data = super().clean()
        values = {}
        for code, concept in self.concepts.items():
            value = data.get(code)
            if value is None:
                continue
            if not concept.plausible(float(value)):
                self.add_error(
                    code,
                    _("This value is outside what is plausible for %(name)s. Please check value and unit.")
                    % {"name": concept.name},
                )
            values[code] = float(value)
        if not values:
            raise forms.ValidationError(_("Please enter at least one value."))
        data["values"] = values
        return data


def _entry_forms(request, concepts: dict, bound: str | None = None, opened: str | None = None, data=None):
    from . import own

    today = timezone.localdate()
    context = own.body_context(request.user, today)
    found = own.enterable(concepts)
    forms_by_area = []
    for area in own.AREAS:
        items = found[area]
        if area == "body":
            items = [
                c
                for c in items
                if not c.code.startswith("kindly:skinfold.") or c.code in own.caliper_sites(context["formula"])
            ]
        if not items:
            continue
        posted = (data if data is not None else request.POST) if bound == area else None
        form = EntryForm(posted, concepts=items, initial={"day": today}, prefix=area)
        entry = {
            "area": area,
            "name": DOMAINS.get(area, area),
            "form": form,
            "open": area in (bound, opened),
            "summary": own.summary(items),
        }
        if area == "body":
            entry["groups"] = [
                (_("Scales"), form.values_of(own.SCALES), "scales"),
                (_("Tape measure"), form.values_of(own.TAPE), "tape"),
                (_("Caliper"), form.values_of(own.CALIPER), "caliper"),
            ]
            entry["missing_tape"] = own.missing(context, "tape")
            entry["missing_caliper"] = own.missing(context, "caliper")
        else:
            entry["fields"] = [form[c.code] for c in items]
        forms_by_area.append(entry)
    return forms_by_area


def save_own(request, area: str, data) -> dict | None:
    """Values of one area entered by hand (ADR-0040), from ``data`` (the form's fields, prefixed with the area):
    {} when stored (what there is to say goes to the messages), {field: [what is wrong]} when not ("" for the
    whole form), None when the area does not exist. For the page's form and the API."""
    from . import own as entries

    sections = _entry_forms(request, catalogue(), bound=area, data=data)
    section = next((s for s in sections if s["area"] == area), None)
    if section is None:
        return None
    form = section["form"]
    if not form.is_valid():
        return {
            ("" if field == "__all__" else field): [str(e) for e in errors] for field, errors in form.errors.items()
        }
    record = entries.save(request, area, form.cleaned_data["values"], form.moment())
    entries.saved_message(request, record)
    return {}


def own_sections(request) -> list[dict]:
    """What can be entered by hand, an area each with its fields; for the API."""
    sections = []
    for s in _entry_forms(request, catalogue()):
        fields = lambda bound: [{"code": f.name, "label": str(f.label)} for f in bound]  # noqa: E731
        sections.append(
            {
                "area": s["area"],
                "name": str(s["name"]),
                "summary": s["summary"],
                "fields": fields(s["fields"]) if "fields" in s else [],
                "groups": [
                    {"legend": str(legend), "key": key, "fields": fields(bound)}
                    for legend, bound, key in s.get("groups", [])
                ],
                "missing_tape": [str(m) for m in s.get("missing_tape", [])],
                "missing_caliper": [str(m) for m in s.get("missing_caliper", [])],
            }
        )
    return sections


def own_rows(request) -> list[dict]:
    """The person's last own entries with their values and what kindly calculated from them."""
    from . import own as entries

    concepts = catalogue()
    rows = []
    for record in entries.entries(request.user.subject_id).order_by("-occurred_at")[:ENTRY_LIST]:
        p = record.payload
        entered = p.get("values") or ({p["concept"]: p.get("value")} if p.get("concept") else {})
        items = [
            f"{concepts[c].name}: {fmt(float(v), concepts[c])} {shown_unit(concepts[c].unit, c)}".strip()
            for c, v in entered.items()
            if c in concepts and isinstance(v, (int, float))
        ]
        rows.append({"id": record.pk, "at": record.occurred_at, "items": items + entries.calculated(record)})
    return rows


def drop_own(request, pk) -> bool:
    """Deletes one of the person's own entries; False when it is not theirs."""
    from . import own as entries

    record = entries.entries(request.user.subject_id).filter(pk=pk).first()
    if record is None:
        return False
    record.delete()  # its values go with it (database cascade)
    messages.success(request, _("The entry has been deleted."))
    return True


def _own_page():
    from core import spa

    return spa.shell("own", gettext_lazy("Manual entries"))


_OWN_PAGE = _own_page()


@login_required
def own(request):
    """Manual entries (ADR-0040) are a page of the app (ADR-0162). A form posted here, as pages that have not moved
    do, is stored the same way; what is wrong with it is said as a message."""
    ensure_subject(request.user.subject_id)
    if request.method != "POST":
        return _OWN_PAGE(request)
    area = request.POST.get("area") or ""
    errors = save_own(request, area, request.POST)
    for found in (errors or {}).values():
        for text in found:
            messages.error(request, text)
    return redirect(reverse("health:own") + (f"?open={area}#area-{area}" if errors is not None else ""))


own.spa_frame = "own"  # type: ignore[attr-defined]  # an address of the app (core.spa.routes)


@login_required
@require_POST
def own_delete(request, pk):
    if not drop_own(request, pk):
        raise Http404
    return redirect("health:own")
