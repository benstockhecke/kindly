"""
The API of "my data" (ADR-0162): typed in and out, the contract of the app's pages under frontend/src/features.
Every call runs in the person's own context (Row-Level Security), like the pages did.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from django.utils import timezone
from ninja import Router, Schema
from ninja.errors import HttpError

from core.said import Outcome, outcome

router = Router(tags=["health"])


class Interval(Schema):
    start: datetime
    end: datetime


class NightSpan(Schema):
    key: Literal["sleep", "mask"]
    source: Literal["device", "watch"]
    intervals: list[Interval]


class NightEvent(Schema):
    at: datetime
    kind: Literal["obstructive", "central", "hypopnea", "other"]
    type: str
    seconds: float | None


class NightSeries(Schema):
    key: Literal["leak", "pressure", "resp_rate", "pulse", "spo2"]
    unit: str
    source: Literal["device", "watch"]
    reach: int  # seconds around a point in which the series has a value
    gap: int  # seconds after which the line is broken
    points: list[tuple[int, float]]  # (seconds since 1970, value)


class NightPhases(Schema):
    deep: int
    light: int
    rem: int
    awake: int


class NightFigures(Schema):
    mask_minutes: int | None
    sleep_minutes: int | None
    events: int | None
    large_leak_minutes: int | None
    lowest_spo2: float | None


class Night(Schema):
    """One night with the CPAP device and the watch (ADR-0161). ``day`` is the day of waking up."""

    day: date
    time_zone: str
    empty: bool
    start: datetime | None
    end: datetime | None
    spans: list[NightSpan]
    events: list[NightEvent]
    events_recorded: bool
    series: list[NightSeries]
    phases: NightPhases | None
    figures: NightFigures | None


class Quantity(Schema):
    """A value as measured, with what the app needs to write it (frontend/src/app/format.ts: amount)."""

    name: str
    value: float
    unit: str
    decimals: int
    duration: int | None  # minutes per unit when the value is a duration
    clock: Literal["h"] | None  # a time of day, stored as hours since midnight


class NightPart(Schema):
    source: str
    intervals: list[Interval]
    minutes: int | None
    values: list[Quantity]


class NightMember(Schema):
    record: int
    source: str
    start: datetime | None
    end: datetime | None


class JoinOffer(Schema):
    records: list[int]
    day: date
    start: datetime
    end: datetime


class NightRow(Schema):
    day: date
    main: bool  # the main sleep of its day; otherwise a nap
    records: list[int]
    parts: list[NightPart]
    members: list[NightMember]
    join_with: JoinOffer | None


class LinkingMethod(Schema):
    name: str
    version: int


class NightList(Schema):
    """The nights of the last ``days`` days, the newest first, linked across sources (ADR-0016)."""

    days: int
    method: LinkingMethod
    has_cpap: bool
    total: int
    nights: list[NightRow]


class JoinIn(Schema):
    groups: list[list[int]]


class SeparateIn(Schema):
    record: int
    members: list[int]


class Done(Schema):
    done: bool


@router.get("/nights", response=NightList, operation_id="health_nights")
def nights(request, limit: int = 14):
    from . import nights as listed

    return listed.listing(request, limit)


@router.post("/nights/join", response=Done, operation_id="health_nights_join")
def nights_join(request, data: JoinIn):
    """Two entries count as one night from now on."""
    from .linking import KINDS
    from .views import join_groups

    if not join_groups(request, KINDS["sleep"], data.groups):
        raise HttpError(404, "not two entries of your own")
    return {"done": True}


@router.post("/nights/separate", response=Done, operation_id="health_nights_separate")
def nights_separate(request, data: SeparateIn):
    """One recording is taken out of its night."""
    from .linking import KINDS
    from .views import separate_record

    if not separate_record(request, KINDS["sleep"], data.record, data.members):
        raise HttpError(404, "not a recording of your own")
    return {"done": True}


@router.get("/nights/{day}", response=Night, operation_id="health_night")
def night(request, day: date):
    from . import night as course

    return course.payload(request.user.subject_id, day, timezone.get_current_timezone())


class TrainingPart(Schema):
    source: str
    activity: str
    values: list[Quantity]


class TrainingRow(Schema):
    start: datetime | None
    linked: bool  # recorded by several sources
    records: list[int]
    parts: list[TrainingPart]
    members: list[NightMember]
    join_with: JoinOffer | None


class LoadChart(Schema):
    """Fitness and fatigue over 90 days as points of two lines, drawn by the server into a box."""

    width: int
    height: int
    ctl: str
    atl: str


class TrainingLoad(Schema):
    """Exponentially weighted means over 42 and 7 days (Banister); form is fitness minus fatigue."""

    fitness: float
    fatigue: float
    form: float
    words: str  # the sentence about the form, the product's statement
    by_minutes: bool  # measured in minutes of training, because no source gives a load
    chart: LoadChart | None


class TrainingList(Schema):
    method: LinkingMethod
    trainings: list[TrainingRow]
    load: TrainingLoad | None


@router.get("/trainings", response=TrainingList, operation_id="health_trainings")
def trainings(request):
    from . import trainings as listed

    return listed.listing(request)


@router.post("/trainings/join", response=Done, operation_id="health_trainings_join")
def trainings_join(request, data: JoinIn):
    """Two entries count as one training from now on."""
    from .linking import KINDS
    from .views import join_groups

    if not join_groups(request, KINDS["training"], data.groups):
        raise HttpError(404, "not two entries of your own")
    return {"done": True}


@router.post("/trainings/separate", response=Done, operation_id="health_trainings_separate")
def trainings_separate(request, data: SeparateIn):
    """One recording is taken out of its training."""
    from .linking import KINDS
    from .views import separate_record

    if not separate_record(request, KINDS["training"], data.record, data.members):
        raise HttpError(404, "not a recording of your own")
    return {"done": True}


class Muscle(Schema):
    key: str
    name: str
    level: int  # 0 none to 3 strong
    trained: bool  # trained the day before (from the workouts)


class SorenessLevel(Schema):
    level: int
    name: str


class BodyShape(Schema):
    key: str  # the muscle group
    svg: str


class BodyFigure(Schema):
    """One side of the body map: kindly's own drawing as SVG markup (constants of health/soreness.py)."""

    side: Literal["front", "back"]
    label: str
    defs: str
    outline: str
    lines: str
    shapes: list[BodyShape]


class SorenessDay(Schema):
    """Muscle soreness of one day (ADR-0081). Every day starts empty."""

    day: date
    is_today: bool
    previous: date
    next: date | None
    entered: datetime | None
    muscles: list[Muscle]
    levels: list[SorenessLevel]
    trained: bool
    figures: list[BodyFigure]


class SorenessIn(Schema):
    day: date
    levels: dict[str, int]  # {muscle group: 0 to 3}


@router.get("/soreness/{day}", response=SorenessDay, operation_id="health_soreness")
def soreness(request, day: date):
    from . import soreness as body_map

    return body_map.payload(request.user.subject_id, day)


@router.post("/soreness", response=Outcome, operation_id="health_soreness_save")
def soreness_save(request, data: SorenessIn):
    from django.http import QueryDict

    from . import soreness as body_map

    post = QueryDict(mutable=True)
    post["day"] = data.day.isoformat()
    for key, level in data.levels.items():
        if key in body_map.KEYS:
            post[key] = str(level)
    body_map.store(request, post)
    return outcome(request)


# --- Reading pages of "My data": habits, meals, all own entries -------------------------------------------


class HabitDay(Schema):
    day: date
    status: Literal["completed", "skipped", "failed", "inprogress", ""]  # "": not due


class Habit(Schema):
    name: str
    bad: bool  # a habit the person wants to break
    meta: list[str]  # "kept on 21 of 30 days", the habit's areas
    days: list[HabitDay]


class Habits(Schema):
    """Habits from Habitify over the last seven days (ADR-0092). No streaks, no percentages (ADR-0110)."""

    connected: bool
    days: list[date]
    habits: list[Habit]
    connect: str


class Macros(Schema):
    kcal: float | None
    fat: float | None
    carbs: float | None
    protein: float | None


class MealEntry(Macros):
    name: str
    amount: str
    time: str


class Meal(Macros):
    name: str  # "": without a meal
    entries: list[MealEntry]


class NutrientRow(Schema):
    name: str
    shown: str  # the amount as people read it
    unit: str


class NutrientGroup(Schema):
    group: str
    open: bool
    rows: list[NutrientRow]


class Counted(Schema):
    entry: str
    food: str
    grams: int
    ciqual: bool  # from the French table; otherwise the German one


class Nutrients(Schema):
    """Estimated from food tables (ADR-0089): what the food diary does not record. Estimates, not measurements."""

    coverage: int  # per cent of the day's energy the estimate covers
    groups: list[NutrientGroup]
    matched: list[Counted]
    entries: int


class MealsDay(Schema):
    day: date
    previous: date
    next: date | None
    meals: list[Meal]
    totals: Macros | None  # None: no food diary entries for this day
    nutrients: Nutrients | None


class JournalRow(Schema):
    kind: str
    label: str
    icon: str
    time: str | None  # "07:31"
    text: str
    href: str | None  # where the entry can be changed


class JournalDay(Schema):
    day: date
    rows: list[JournalRow]


class JournalKind(Schema):
    key: str
    label: str


class Journal(Schema):
    """Everything the person entered themselves, newest first, two weeks at a time."""

    start: date
    end: date
    older: date
    today: date
    kind: str | None
    kinds: list[JournalKind]  # empty when there is only one kind
    days: list[JournalDay]


@router.get("/habits", response=Habits, operation_id="health_habits")
def habits(request):
    from django.urls import reverse

    from sources.models import SourceConnection

    from . import habits as H

    subject_id = request.user.subject_id
    found = H.overview(subject_id, timezone.localdate(), days=7)
    return {
        "connected": SourceConnection.objects.filter(subject_id=subject_id, source="habitify").exists(),
        "days": found["days"],
        "habits": [{k: h[k] for k in ("name", "bad", "meta", "days")} for h in found["habits"]],
        "connect": reverse("sources:detail", args=["habitify"]),
    }


@router.get("/meals/{day}", response=MealsDay, operation_id="health_meals")
def meals(request, day: date):
    from datetime import timedelta

    from core.contributions import meal_nutrients

    from . import meals as M

    today = timezone.localdate()
    chosen = min(day, today)
    found = M.day(request.user.subject_id, chosen)
    estimate, groups = meal_nutrients(request.user.subject_id, chosen, found) if found else (None, [])
    nutrients = None
    if estimate:
        nutrients = {
            "coverage": estimate["coverage"],
            "entries": estimate["entries"],
            "groups": [
                {
                    "group": str(g["group"]),
                    "open": bool(g["open"]),
                    "rows": [
                        {"name": str(r["name"]), "shown": str(r["shown"]), "unit": str(r["unit"])} for r in g["rows"]
                    ],
                }
                for g in groups
            ],
            "matched": [
                {"entry": m["entry"], "food": m["food"], "grams": m["grams"], "ciqual": m["source"] == "ciqual"}
                for m in estimate["matched"]
            ],
        }
    return {
        "day": chosen,
        "previous": chosen - timedelta(days=1),
        "next": chosen + timedelta(days=1) if chosen < today else None,
        "meals": found["meals"] if found else [],
        "totals": found["totals"] if found else None,
        "nutrients": nutrients,
    }


@router.get("/entries", response=Journal, operation_id="health_entries")
def entries(request, until: date | None = None, kind: str | None = None):
    from . import journal

    subject_id = request.user.subject_id
    today = timezone.localdate()
    end = min(until, today) if until else today
    kind = kind if kind in journal.KINDS else None
    found = journal.entries(subject_id, end, kind)
    present = journal.entries(subject_id, end)["present"] if kind else found["present"]
    kinds = [{"key": k, "label": str(v[0])} for k, v in journal.KINDS.items() if k in present or k == kind]
    return {
        "start": found["start"],
        "end": found["end"],
        "older": found["older"],
        "today": today,
        "kind": kind,
        "kinds": kinds if len(kinds) > 1 else [],
        "days": [
            {
                "day": day,
                "rows": [
                    {
                        "kind": r["kind"],
                        "label": str(r["label"]),
                        "icon": r["icon"],
                        "time": r["time"].strftime("%H:%M") if r.get("time") else None,
                        "text": str(r["text"]),
                        "href": r.get("url") or None,
                    }
                    for r in rows
                ],
            }
            for day, rows in found["days"]
        ],
    }


# --- Laboratory values, the order of the sources, the linking methods ---------------------------------------


class LabRow(Schema):
    id: int
    day: date
    name: str
    history: str  # the value's own page
    entered: str  # as typed, with its unit
    flag: Literal["", "low", "high"]  # against the report's own reference range, a neutral mark
    reference: str
    edit: str
    note: str  # the person's comment, e.g. the laboratory's note on the range


class LabList(Schema):
    rows: list[LabRow]
    new: str


class OrderedSource(Schema):
    key: str
    label: str
    kind: str  # "wearable", "medical device" ...


class AgainstRule(Schema):
    first: str
    first_kind: str
    second: str
    second_kind: str


class SourceArea(Schema):
    key: str
    name: str
    own: bool  # the person's own order; otherwise the basic rule
    sources: list[OrderedSource]
    against: list[AgainstRule]  # where the order goes against the basic rule


class SourceOrder(Schema):
    areas: list[SourceArea]
    back: str


class MoveSource(Schema):
    area: str
    source: str = ""
    move: Literal["up", "down", "reset"]


class LinkingParam(Schema):
    name: str
    label: str
    unit: str
    minimum: int
    maximum: int
    value: int


class LinkingOption(Schema):
    key: str
    name: str
    description: str
    version: int
    reference: str  # where the idea comes from (a URL), or ""
    selected: bool
    params: list[LinkingParam]


class LinkingSection(Schema):
    kind: str
    label: str
    default: str
    options: list[LinkingOption]


class Linking(Schema):
    sections: list[LinkingSection]
    back: str


class LinkingIn(Schema):
    method: str
    params: dict[str, int] = {}


@router.get("/lab", response=LabList, operation_id="health_lab")
def lab(request):
    from django.urls import reverse

    from . import views

    return {"rows": views.lab_rows(request), "new": reverse("health:lab_new")}


@router.delete("/lab/{pk}", response=Outcome, operation_id="health_lab_delete")
def lab_delete(request, pk: int):
    from . import views

    if not views.drop_lab(request, pk):
        raise HttpError(404, "not a laboratory value of your own")
    return outcome(request)


@router.get("/source-order", response=SourceOrder, operation_id="health_source_order")
def source_order(request):
    from django.urls import reverse

    from . import views

    return {"areas": views.source_areas(), "back": reverse("health:index")}


@router.post("/source-order", response=Outcome, operation_id="health_source_order_move")
def source_order_move(request, data: MoveSource):
    """A change counts backwards: daily values, trends and analyses are computed again."""
    from . import views

    if not views.order_sources(request, data.area, data.source, data.move):
        raise HttpError(404, "no such area to order")
    return outcome(request)


@router.get("/linking", response=Linking, operation_id="health_linking")
def linking(request):
    from django.urls import reverse

    from . import views

    return {"sections": views.linking_sections(request.user.subject_id), "back": reverse("health:index")}


@router.put("/linking/{kind}", response=Outcome, operation_id="health_linking_choose")
def linking_choose(request, kind: str, data: LinkingIn):
    from . import views

    if views.choose_linking(request, kind, data.method, data.params) is None:
        raise HttpError(404, "no such kind or method")
    return outcome(request)


# --- "My values": the overview ---------------------------------------------------------------------------


class SourceMark(Schema):
    """Where a value comes from: the source's logo or an icon, and whether AI was involved."""

    label: str
    icon: str | None
    logo: str | None
    ai: bool


class TileChart(Schema):
    unit: str
    decimals: int
    duration: int | None
    clock: Literal["h"] | None
    sparse: bool  # laboratory values: single points, no line through months
    events: bool  # few levels a day (bleeding, headache): a dot on each day it happened
    soft: bool  # the person's own ratings: softer words under the number
    series: list[tuple[date, float]]  # a year of daily values


class ValueTile(Schema):
    code: str
    name: str
    short: str
    area: str
    href: str
    value: str  # the main number as people read it
    unit: str  # after the number, where the number does not carry it
    rated: bool  # the number is the assessment's (health.assess); its words may still be empty
    tone: Literal["neutral", "good", "attention"]
    words: str
    guideline: str | None
    meta: str  # what the number is ("7-day average"), its day, what there is so far today
    mark: SourceMark | None
    chart: TileChart


class ValueArea(Schema):
    key: str
    name: str
    description: str
    tiles: list[ValueTile]


class ValuesLinks(Schema):
    month: str
    own: str
    linking: str
    source_order: str
    sources: str
    entry: str


class AreaChip(Schema):
    key: str
    name: str
    description: str


class Values(Schema):
    key: list[ValueTile]  # at a glance; not repeated in their areas
    areas: list[ValueArea]
    chips: list[AreaChip]  # every area with a value, also those whose values all stand at a glance
    links: ValuesLinks


def _tile(t: dict, chart: dict) -> dict:
    from django.urls import reverse
    from django.utils import formats
    from django.utils.translation import gettext as _

    from .units import shown_unit

    found = t["a"] or {}
    rated = bool(found.get("value"))
    short_date = formats.date_format(t["day"], "SHORT_DATE_FORMAT")
    if rated:
        meta = str(found["label"])
        of_day = formats.date_format(found["day"], "SHORT_DATE_FORMAT")
        if found["aggregation"] == "day" and meta != of_day:
            meta += f" ({of_day})"
        if found.get("so_far"):
            meta += f" · {_('so far today')}: {found['so_far']}"
    else:
        meta = short_date
    return {
        "code": t["code"],
        "name": t["concept"].name,
        "short": t["short"],
        "area": t["area"],
        "href": reverse("health:concept", args=[t["code"]]),
        "value": found["value"] if rated else t["value"],
        "unit": "" if rated else shown_unit(t["concept"].unit, t["concept"].code),
        "rated": rated,
        "tone": found.get("tone", "neutral") if rated else "neutral",
        "words": str(found.get("words", "")) if rated else "",
        "guideline": found.get("guideline") if rated else None,
        "meta": meta,
        "mark": {**t["mark"], "label": str(t["mark"]["label"])} if t.get("mark") else None,
        "chart": {k: chart[k] for k in ("unit", "decimals", "duration", "clock", "sparse", "events", "soft", "series")},
    }


@router.get("/values", response=Values, operation_id="health_values")
def values(request):
    from django.urls import reverse

    from . import views

    found = views.overview(request)
    series = found["series"]
    return {
        "key": [_tile(t, series[t["code"]]) for t in found["key"]],
        "areas": [
            {
                "key": area["key"],
                "name": str(area["name"]),
                "description": str(area["description"]),
                "tiles": [_tile(t, series[t["code"]]) for t in area["tiles"]],
            }
            for area in found["areas"]
        ],
        "chips": [{k: str(chip[k]) for k in ("key", "name", "description")} for chip in found["chips"]],
        "links": {
            "month": reverse("health:month"),
            "own": reverse("health:own"),
            "linking": reverse("health:linking"),
            "source_order": reverse("health:source_order"),
            "sources": reverse("sources:index"),
            "entry": reverse("entry"),
        },
    }


# --- The month as a calendar (ADR-0028) ------------------------------------------------------------------


class MonthCell(Schema):
    name: str
    full: str
    value: str  # as people read it in a narrow cell: "6:04", "58"
    unit: str


class MonthAverage(MonthCell):
    count: int  # days with a value in this week


class MonthDay(Schema):
    day: date
    inside: bool  # a day of this month; the first and last week also show their neighbours
    today: bool
    future: bool
    values: list[MonthCell]


class MonthWeek(Schema):
    number: int
    cover: int | None  # days with values, when the same for all values of the week
    days: list[MonthDay]
    average: list[MonthAverage]  # per value the average per day


class MonthChoice(Schema):
    code: str
    name: str
    checked: bool


class Month(Schema):
    first: date
    previous: date
    following: date | None
    this_month: bool
    weekdays: list[date]
    weeks: list[MonthWeek]
    shown: bool  # at least one chosen value has data in this month
    missing: list[str]  # chosen values without data in this month
    available: list[MonthChoice]
    max_values: int
    back: str


class MonthValues(Schema):
    codes: list[str]


@router.get("/month/{month}", response=Month, operation_id="health_month")
def month(request, month: str):
    """``month``: "2026-11"; anything else is this month, a month to come is this month too."""
    from django.urls import reverse

    from . import views

    return {**views.month_calendar(request, month), "back": reverse("health:index")}


@router.put("/month-values", response=MonthValues, operation_id="health_month_values")
def month_values(request, data: MonthValues):
    """The values the calendar shows, kept in the account; the answer is what was stored."""
    from . import views

    return {"codes": views.choose_month_values(request, data.codes)}


# --- One value: its history ---------------------------------------------------------------------------


class OtherSource(Schema):
    label: str
    value: str


class ValueRow(Schema):
    day: date
    value: str
    mark: SourceMark | None
    others: list[OtherSource]  # what other sources measured on the same day


class Recent(Schema):
    n: int
    mean: str
    low: str
    high: str


class ValueSummary(Schema):
    count: int
    first: date
    last: date
    low: str
    high: str
    recent: Recent | None = None  # the last 14 days, from three values on


class ValueHistory(Schema):
    code: str
    name: str
    about: str  # what the value is, in a sentence; "" when there is none
    unit: str
    summary: ValueSummary
    chart: dict  # for the site's chart of one value (static/js/values.js)
    rows: list[ValueRow]
    back: str


@router.get("/values/{code}", response=ValueHistory, operation_id="health_value")
def value(request, code: str):
    from django.urls import reverse

    from . import views
    from .units import shown_unit

    found = views.value_history(request, code)
    if found is None:
        raise HttpError(404, "no such value of your own")
    concept = found["concept"]
    return {
        "code": concept.code,
        "name": concept.name,
        "about": str(found["about"] or ""),
        "unit": shown_unit(concept.unit, concept.code),
        "summary": found["summary"],
        "chart": found["series"],
        "rows": [
            {
                "day": r["day"],
                "value": r["value"],
                "mark": {**r["mark"], "label": str(r["mark"]["label"])} if r.get("mark") else None,
                "others": [{"label": label, "value": text} for label, text in r["others"]],
            }
            for r in found["rows"]
        ],
        "back": reverse("health:index"),
    }


# --- Manual entries (ADR-0040) ----------------------------------------------------------------------------


class OwnField(Schema):
    code: str
    label: str  # the value's name with its unit


class OwnGroup(Schema):
    legend: str
    key: Literal["scales", "tape", "caliper"]
    fields: list[OwnField]


class OwnSection(Schema):
    area: str
    name: str
    summary: str  # a few names of the area's values
    fields: list[OwnField]  # empty when the area has groups
    groups: list[OwnGroup]
    missing_tape: list[str]  # what the profile lacks for the calculations
    missing_caliper: list[str]


class OwnRow(Schema):
    id: int
    at: datetime | None
    items: list[str]


class OwnEntries(Schema):
    sections: list[OwnSection]
    rows: list[OwnRow]
    today: date
    lab: str
    profile: str


class OwnIn(Schema):
    area: str
    day: str  # as typed: the server says when it lies in the future or is no date
    time: str = ""
    values: dict[str, str] = {}  # {concept code: the number as typed}


class OwnOutcome(Outcome):
    errors: dict[str, list[str]]  # {concept code, "day" or "": what is wrong}


@router.get("/own", response=OwnEntries, operation_id="health_own")
def own(request):
    from django.urls import reverse

    from . import views

    return {
        "sections": views.own_sections(request),
        "rows": views.own_rows(request),
        "today": timezone.localdate(),
        "lab": reverse("health:lab"),
        "profile": reverse("personal_settings"),
    }


@router.post("/own", response=OwnOutcome, operation_id="health_own_save")
def own_save(request, data: OwnIn):
    """Values entered by hand; own entries count first on their day. The numbers are read as typed."""
    from django.http import QueryDict

    from . import views

    post = QueryDict(mutable=True)
    post[f"{data.area}-day"] = data.day
    post[f"{data.area}-time"] = data.time
    for code, text in data.values.items():
        post[f"{data.area}-{code}"] = text
    errors = views.save_own(request, data.area, post)
    if errors is None:
        raise HttpError(404, "no such area")
    return {**outcome(request), "saved": not errors, "errors": errors}


@router.delete("/own/{pk}", response=Outcome, operation_id="health_own_delete")
def own_delete(request, pk: int):
    from . import views

    if not views.drop_own(request, pk):
        raise HttpError(404, "not an entry of your own")
    return outcome(request)


# --- Entering and changing a laboratory value --------------------------------------------------------------


class LabChoice(Schema):
    code: str
    name: str
    unit: str


class LabGroup(Schema):
    name: str
    concepts: list[LabChoice]


class LabChoices(Schema):
    groups: list[LabGroup]


class UnitChoice(Schema):
    value: str
    label: str


class LabValues(Schema):
    """The fields of the form, as text: numbers are read by the server as typed ("5,6")."""

    value: str = ""
    unit: str = ""
    sampled_on: str = ""
    sampled_time: str = ""
    reference_low: str = ""
    reference_high: str = ""
    lab: str = ""
    note: str = ""  # a comment (request, 2026-12-17
    name: str = ""  # the name of a value entered once ("own"), not in the catalogue


class LabForm(Schema):
    code: str
    name: str
    own: bool  # a value that is not in the catalogue: name and unit as typed
    units: list[UnitChoice]
    stored_as: str  # the unit the value is converted to, when it can be entered in several; else ""
    changing: bool
    values: LabValues


class FormOutcome(Outcome):
    errors: dict[str, list[str]]  # {field, or "" for the whole form: what is wrong}


def _lab_post(data: LabValues):
    from django.http import QueryDict

    post = QueryDict(mutable=True)
    for key, text in data.dict().items():
        post[key] = text
    return post


@router.get("/lab-choices", response=LabChoices, operation_id="health_lab_choices")
def lab_choices(request):
    from . import views

    return {"groups": views.lab_choices()}


@router.get("/lab-form", response=LabForm, operation_id="health_lab_form")
def lab_form(request, concept: str | None = None, record: int | None = None):
    """The form of a new value (``concept``) or of one of the person's own values (``record``)."""
    from . import views

    found = views.lab_form(request, code=concept, pk=record)
    if found is None:
        raise HttpError(404, "no such laboratory value")
    return found


@router.post("/lab", response=FormOutcome, operation_id="health_lab_save")
def lab_save(request, concept: str, data: LabValues):
    from . import views

    errors = views.save_lab(request, _lab_post(data), code=concept)
    if errors is None:
        raise HttpError(404, "no such laboratory value")
    return {**outcome(request), "saved": not errors, "errors": errors}


@router.put("/lab/{pk}", response=FormOutcome, operation_id="health_lab_change")
def lab_change(request, pk: int, data: LabValues):
    """A change is a new record in place of the old one: raw data are never rewritten."""
    from . import views

    errors = views.save_lab(request, _lab_post(data), pk=pk)
    if errors is None:
        raise HttpError(404, "not a laboratory value of your own")
    return {**outcome(request), "saved": not errors, "errors": errors}


class FeelIn(Schema):
    feel: int


@router.post("/training-feel", response=Outcome, operation_id="health_training_feel")
def training_feel(request, data: FeelIn):
    """The answer to "How do you feel today?" (Zielgruppen Z4): the own answer comes before the numbers."""
    from .readiness import FEELINGS, save_feeling

    if data.feel in FEELINGS:
        save_feeling(request, data.feel)
    return outcome(request)
