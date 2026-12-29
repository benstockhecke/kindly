"""
The API of the start page (ADR-0162; the page: frontend/src/features/home). It gives what the page of
``home/views.py`` shows, from the same collection step (``views.collect``), so both say the same while the
widgets move one kind after the other.

What is text and what is a number: the words of an assessment (health.assess: the label, the value as people read
it, the rating, the hint of a guideline) come finished from the server, in the person's language and form of
address, because they are the product's statement and stand in one place. What the app draws itself (the curve,
the band of the usual range) comes raw.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from django.http import QueryDict
from django.urls import reverse
from django.utils import timezone
from ninja import Router, Schema

from core.said import Outcome, outcome
from health.api import SorenessDay

router = Router(tags=["home"])


class Notice(Schema):
    """Something waits for the person: a line above the widgets with a link."""

    kind: Literal["contacts", "calendar", "tasks", "packages", "modules"]
    count: int
    href: str


class Statement(Schema):
    overall: str
    notable: str
    link: str | None


class ValueBody(Schema):
    """One value, rated as on every other page (health.assess, ADR-0071)."""

    kind: Literal["value"]
    name: str
    href: str
    label: str  # "7-day average", "Yesterday", a date
    value: str | None  # as people read it: "7 h 12 min", "8.412 steps"
    tone: Literal["neutral", "good", "attention"]
    words: str  # the rating, "" without one
    guideline: str | None
    meta: str  # "Last night: 6 h 50 min", "so far today: 3.120 steps" or the source
    sentence: str  # the whole assessment, for screen readers
    usual: str  # the usual range in numbers, "" without one
    days: int
    band: tuple[float, float] | None
    series: list[tuple[date, float]]
    unit: str
    decimals: int
    duration: int | None
    clock: Literal["h"] | None


class Link(Schema):
    label: str
    href: str


class Occurrence(Schema):
    """An open reminder that is due: the app can mark it done (POST /api/v1/reminders/done)."""

    uid: str
    day: date
    time: str


class TodayLine(Schema):
    time: str  # "08:00" or ""
    title: str
    href: str | None
    status: Literal["suggested", "done"] | None  # of a calendar entry
    later: bool  # a reminder that is not due yet
    done: Occurrence | None


class TodayBody(Schema):
    """Today (ADR-0047): the calendar of the day and what is due."""

    kind: Literal["today"]
    lines: list[TodayLine]
    daily: list[Link]  # the entry of the day of the person's topics
    calendar: str
    diary: str
    plan: str


class PatternCard(Schema):
    name: str
    text: str
    href: str
    also: list[str]


class PatternsBody(Schema):
    kind: Literal["patterns"]
    cards: list[PatternCard]
    updating: bool
    href: str


class TrendCard(Schema):
    name: str
    text: str
    href: str
    path: str  # the course and the trend's steps, drawn by the analysis into a box of 300 x 110
    line: str


class TrendsBody(Schema):
    kind: Literal["trends"]
    cards: list[TrendCard]
    mine: bool  # the trends the person watches, not the striking ones
    updating: bool
    href: str


class SleepMonth(Schema):
    month: str
    sri: str
    width: float  # 0 to 100


class SleepRegularityBody(Schema):
    kind: Literal["sleep_regularity"]
    text: str | None  # None: no result yet
    months: list[SleepMonth]
    href: str | None
    updating: bool


class ShareGiven(Schema):
    label: str
    domains: str
    looked: str | None  # how long ago, in words ("3 Tage"); None: not yet
    until: date | None


class ShareReceived(Schema):
    email: str
    href: str


class SharesBody(Schema):
    kind: Literal["shares"]
    mine: list[ShareGiven]
    to_me: list[ShareReceived]
    href: str


class SourceRow(Schema):
    label: str
    status: str
    ok: bool
    measured: date | None  # the newest values
    has_data: bool
    imported: str | None  # how long ago, in words


class SourcesBody(Schema):
    kind: Literal["sources"]
    rows: list[SourceRow]
    href: str


class AdviceAppointment(Schema):
    ref: str
    title: str
    when: str  # "Mo 14.12. 16:30–18:00"


class AdviceItem(Schema):
    title: str  # what to do, readable at a glance
    text: str  # why
    cancel: list[AdviceAppointment]  # the appointments it would leave out, to remove from the calendar (ADR-0182)
    removed: list[AdviceAppointment]  # those already removed with the button: the recommendation is done


class AdviceBody(Schema):
    """The assistant's morning analysis (ADR-0172): its newest recommendations of one horizon."""

    kind: Literal["advice"]
    horizon: Literal["today", "week", "general"]
    on: bool  # switched on in the assistant settings
    asked: bool  # this horizon is asked for in the settings
    ready: bool  # the assistant has a key
    running: bool  # an analysis is being made right now
    items: list[AdviceItem]
    at: datetime | None  # when the shown recommendations were made
    settings: str


class AssistantChatBody(Schema):
    """The chat on the start page (ADR-0176): its messages come from /api/v1/assistant/chat."""

    kind: Literal["assistant_chat"]
    ready: bool
    settings: str


class MedsTodayLine(Schema):
    uid: str
    slot: str  # "08:00"
    label: str
    dose: str
    supplement: bool
    state: Literal["open", "taken", "skipped"]
    assumed: bool  # entered by kindly: the medication counts as taken unless the person says otherwise
    later: bool  # its time has not come yet


class MedsTodayBody(Schema):
    """Today's planned intakes to tick off (request, 2026-12-15; none taken when needed."""

    kind: Literal["meds_today"]
    today: date
    lines: list[MedsTodayLine]
    href: str  # the medications page


class TaskLine(Schema):
    title: str
    due: date | None
    overdue: bool
    href: str  # the task at the service


class TasksBody(Schema):
    """The newest open tasks of a chosen space or project (ADR-0177)."""

    kind: Literal["tasks"]
    state: Literal["ok", "choose", "none", "waiting", "empty"]
    place: str
    name: str
    items: list[TaskLine]
    open: int


class Choice(Schema):
    value: str
    label: str


class WeatherDay(Schema):
    day: date
    sky: str  # in words: "Partly cloudy"
    icon: str  # of the sprite: "cloud-sun"
    high: float | None
    low: float | None
    rain: float | None  # mm
    rain_chance: float | None  # %
    wind: float | None  # km/h, highest
    uv: float | None
    sunshine: float | None  # hours
    sunrise: str | None  # "08:12"
    sunset: str | None


class WeatherBody(Schema):
    """The forecast at the person's place (ADR-0173), from the weather source."""

    kind: Literal["weather"]
    connected: bool
    days: list[WeatherDay]
    show: list[str]  # besides sky and temperature: "rain", "wind", "uv", "sun"
    fetched: datetime | None
    href: str


class AgendaItem(Schema):
    time: str  # "" all day
    end: str
    title: str
    place: str
    source: str  # the calendar's name; "" for an entry made in kindly
    color: str  # the same for every entry of one calendar ("own": made in kindly)
    suggested: bool
    past: bool  # today, already over


class AgendaDay(Schema):
    day: date
    items: list[AgendaItem]


class CalendarBody(Schema):
    """The next days (ADR-0173): own entries and connected calendars."""

    kind: Literal["calendar"]
    view: Literal["list", "timeline"]
    days: list[AgendaDay]
    calendars: list[Choice]  # each calendar read, one by one
    colours: dict[str, str]  # chosen colour by calendar (item.color): "own", "c0" to "c7" (request, 2026-12-18
    href: str


class WeekReviewBody(Schema):
    kind: Literal["week_review"]
    first: date
    last: date
    watch: list[str]
    good: list[str]


class Scale(Schema):
    """A slider of the diary (ADR-0041): 0 to 100 in steps of five, with examples for each step."""

    key: str
    text: str
    low: str
    high: str
    examples: dict[str, str]  # {"0": "...", "5": "..."}


class Rated(Schema):
    at: datetime  # when it was entered
    value: int  # 0 to 100, as on the slider


class CheckinBody(Schema):
    kind: Literal["checkin"]
    scales: list[Scale]
    diary: str
    course: Literal["none", "table", "chart"]  # today's course below (request, 2026-12-21
    today: list[Rated]  # today's entries of the slider, in the order of the day; empty when no course is shown
    note: bool  # a free text field for the entry, kept encrypted in the diary (request, 2026-12-21


class EntryField(Schema):
    code: str
    name: str
    unit: str


class QuickEntryBody(Schema):
    """The fields of the chosen entry (ADR-0040)."""

    kind: Literal["quick_entry"]
    entry: str  # "body", "tape", "caliper", "lab" or the code of one value
    fields: list[EntryField]
    labs: list[EntryField]  # for "lab": the values to choose from
    missing: list[str]  # what the profile lacks for the calculation of the body fat
    profile: str
    today: date


class SorenessBody(Schema):
    kind: Literal["soreness"]
    map: SorenessDay


class EntryIn(Schema):
    entry: str
    day: date | None = None
    values: dict[str, str] = {}  # {concept code: the number as typed}
    concept: str | None = None  # for "lab"
    value: str | None = None
    board: str | None = None  # entered in the assistant's widget: "<board id>:<number of the block>"


class ChartBody(Schema):
    """A chart as the analyses compute it (analysis.boards); the site's chart library draws it (ui/charts.ts)."""

    kind: Literal["chart"]
    chart: dict
    periods: list[dict]
    foot: Link | None  # the analysis tab the chart comes from


class ChartMissingBody(Schema):
    kind: Literal["chart_missing"]
    why: Literal["two", "choose", "board"]  # X against Y needs two values; no values; no chart of a tab chosen


class NormalRangeBody(Schema):
    """The normal range of one value (ADR-0028): the 7-day average against the person's own range."""

    kind: Literal["hrv"]
    name: str | None  # None: no range yet
    text: str
    attention: bool
    together: str | None
    chart: dict | None
    href: str | None
    updating: bool


class ConnectionsBody(Schema):
    kind: Literal["connections"]
    rows: list[str]  # each a sentence with its strength, as HTML from the analyses' own templates
    updating: bool
    href: str


class AnalysisCard(Schema):
    name: str
    text: str


class AnalysisBody(Schema):
    """The result of an analysis the person started, in short."""

    kind: Literal["analysis"]
    heading: str | None  # None: none chosen
    findings: list[str]  # HTML from the analyses' own template (analysis/_finding.html)
    cards: list[AnalysisCard]
    text: str | None
    href: str | None


class EmptyBody(Schema):
    kind: Literal["empty"]


class PendingBody(Schema):
    """A widget the app does not show yet: the page of views.py still does."""

    kind: Literal["pending"]


class BoardCard(Schema):
    type: Literal["card"]
    title: str  # what to do or know, at a glance
    text: str  # why
    cancel: list[AdviceAppointment]  # appointments it would leave out, to remove from the calendar (ADR-0182)
    removed: list[AdviceAppointment]  # those already removed: the card is done


class BoardText(Schema):
    type: Literal["text"]
    text: str


class BoardQuestion(Schema):
    type: Literal["ask"]
    index: int  # the block's place: its answer goes as "<board id>:<index>"
    question: str
    answer: Literal["choice", "text", "number"]
    options: list[str]
    unit: str
    answered: str  # "": not yet


class BoardEntry(Schema):
    type: Literal["entry"]
    index: int
    title: str
    once: bool  # today's value once: no date field, and the block goes when saved (request, 2026-12-14
    body: QuickEntryBody  # the fields of the quick entry; saved like it (POST /api/v1/home/entry)


class BoardValue(Schema):
    type: Literal["value"]
    body: ValueBody | EmptyBody


class BoardLink(Schema):
    type: Literal["link"]
    label: str
    href: str


class AssistantBoardBody(Schema):
    """What the assistant put on its widget (ADR-0176): blocks it combines freely."""

    kind: Literal["assistant_board"]
    ready: bool
    proactive: bool  # may speak up by itself: may fill it in the morning or when the start page opens
    id: str  # the board's message, to answer its questions
    blocks: list[BoardCard | BoardText | BoardQuestion | BoardEntry | BoardValue | BoardLink]
    at: datetime | None
    until: datetime | None
    settings: str


class Widget(Schema):
    id: str
    type: str
    title: str
    x: int
    y: int
    w: int
    h: int
    phone: int  # its place on a phone, one below the other (request, 2026-12-18
    settings: dict  # as stored for the widget's kind (home/widgets.py: clean_settings)
    body: (
        ValueBody
        | TodayBody
        | PatternsBody
        | TrendsBody
        | SleepRegularityBody
        | SharesBody
        | SourcesBody
        | WeekReviewBody
        | AdviceBody
        | AssistantChatBody
        | TasksBody
        | MedsTodayBody
        | AssistantBoardBody
        | WeatherBody
        | CalendarBody
        | CheckinBody
        | ChartBody
        | ChartMissingBody
        | NormalRangeBody
        | ConnectionsBody
        | AnalysisBody
        | QuickEntryBody
        | SorenessBody
        | EmptyBody
        | PendingBody
    )


class ChoiceGroup(Schema):
    label: str
    choices: list[Choice]


class Options(Schema):
    """What the settings of the widgets offer (the server checks every choice again when it is stored)."""

    concepts: list[Choice]
    features: list[ChoiceGroup]
    scales: list[Choice]
    normal: list[Choice]
    runs: list[Choice]
    board_charts: list[Choice]  # value: "<board>:<chart>"
    entries: list[ChoiceGroup]
    illness_fields: list[Choice]  # what the quick entry of acute complaints can ask, up to three
    calendars: list[Choice]  # each calendar read, which the calendar widget can leave out or colour
    task_places: list[Choice]  # spaces and projects of the task services, for the tasks widget
    chart_kinds: list[Choice]
    groups: list[Choice]
    periods: list[int]
    smoothing: list[int]
    ma_windows: list[int]


class SettingsIn(Schema):
    settings: dict


class Ill(Schema):
    """While an illness is noted (request, 2026-12-14: a card that leads straight to entering symptoms."""

    heading: str
    status: str  # what was entered today
    warnings: list[str]  # when to see a doctor, from the illness page
    symptoms: str  # where to enter symptoms
    temperature: str
    page: str


class EarlySigns(Schema):
    """Early warning signs from the person's own entries (ADR-0054): only they see this hint."""

    heading: str
    signs: list[str]
    note: str
    crisis_plan: Link


class News(Schema):
    version: str
    items: list[str]


class KindOfWidget(Schema):
    """A kind of widget the person can add, with the sizes it may have (columns, rows)."""

    key: str
    name: str
    description: str
    min: tuple[int, int]
    max: tuple[int, int]


class Place(Schema):
    id: str
    x: int
    y: int
    w: int
    h: int


class Layout(Schema):
    widgets: list[Place]


class NewWidget(Schema):
    type: str


class Added(Schema):
    id: str


class Start(Schema):
    professional: bool  # an account that accompanies others: its start page has not moved yet
    greeting: str
    day_card: str | None
    statement: Statement | None
    notices: list[Notice]
    fixed: bool  # the simple view: a fixed page
    columns: int
    widgets: list[Widget]
    kinds: list[KindOfWidget]  # what can be added; empty for the fixed page
    options: Options | None  # None for the fixed page
    early: EarlySigns | None
    ill: Ill | None  # an illness is noted: straight to the entry
    news: News | None  # the latest changes, during the beta
    intro: bool  # "Where to find what": until the person closes it
    view_mode: str  # where the form "simple or detailed" posts to


def _value(widget, ctx) -> dict:
    from django.utils.translation import gettext as _

    from .views import _value as build

    body = build(widget, ctx)
    if body.get("empty"):
        return {"kind": "empty"}
    found, data = body["a"], body["data"]
    if found.get("single"):
        meta = f"{found['single']['label']}: {found['single']['value']}"
    elif found.get("so_far"):
        meta = f"{_('so far today')}: {found['so_far']}"
    else:
        meta = found.get("source", "")
    return {
        "kind": "value",
        "name": body["short"],
        "href": body["href"],
        "label": str(found.get("label", "")),
        "value": found.get("value"),
        "tone": found["tone"],
        "words": str(found["words"]),
        "guideline": found.get("guideline"),
        "meta": meta,
        "sentence": body["aria"],
        "usual": body["usual"],
        "days": data["days"],
        "band": data["band"],
        "series": data["series"],
        "unit": data["unit"],
        "decimals": data["decimals"],
        "duration": data["duration"],
        "clock": data["clock"],
    }


def _today(widget, ctx) -> dict:
    from . import views

    body = views._today(widget, ctx)
    lines = []
    for line in body["lines"]:
        entry = line.get("entry")
        status = entry["status"] if entry and entry["status"] in ("suggested", "done") else None
        reminder = line.get("reminder")
        lines.append(
            {
                "time": line.get("time") or "",
                "title": str(line["title"]),
                "href": None if entry else line.get("url"),
                "status": status,
                "later": bool(reminder and not line.get("due")),
                "done": {"uid": reminder, "day": line["day"], "time": line["time"]}
                if reminder and line.get("due")
                else None,
            }
        )
    return {
        "kind": "today",
        "lines": lines,
        "daily": [{"label": str(d["label"]), "href": d["url"]} for d in body["daily"]],
        "calendar": reverse("planner:week") + "?view=day",
        "diary": reverse("mind:diary"),
        "plan": reverse("careplan:index"),
    }


def _patterns(widget, ctx) -> dict:
    from . import views

    body = views._patterns(widget, ctx)
    cards = [
        {"name": str(c["name"]), "text": str(c["text"]), "href": c["explore"], "also": [str(n) for n in c["also"]]}
        for c in body["cards"]
    ]
    return {"kind": "patterns", "cards": cards, "updating": bool(body["updating"]), "href": reverse("analysis:explore")}


def _trends(widget, ctx) -> dict:
    from . import views

    body = views._trends(widget, ctx)
    cards = [
        {"name": str(c["name"]), "text": str(c["text"]), "href": c["explore"], "path": c["path"], "line": c["line"]}
        for c in body["cards"]
    ]
    return {
        "kind": "trends",
        "cards": cards,
        "mine": bool(body.get("mine")),
        "updating": bool(body.get("updating")),
        "href": reverse("analysis:trends"),
    }


def _sleep_regularity(widget, ctx) -> dict:
    from . import views

    body = views._sleep_regularity(widget, ctx)
    status = body["status"]
    return {
        "kind": "sleep_regularity",
        "text": str(status["text"]) if status else None,
        "months": [
            {"month": str(m["month"]), "sri": m["sri"], "width": float(m["width"])}
            for m in (status or {}).get("months", [])
        ],
        "href": reverse("analysis:run", args=[status["run"].pk]) if status else None,
        "updating": bool(body["updating"]),
    }


def _ago(moment) -> str | None:
    from django.utils.timesince import timesince

    return timesince(moment) if moment else None


def _shares(widget, ctx) -> dict:
    from . import views

    body = views._shares(widget, ctx)
    mine = [
        {
            "label": s["label"],
            "domains": s["domains"],
            "looked": _ago(s["last"]),
            "until": timezone.localtime(s["until"]).date() if s["until"] else None,
        }
        for s in body["mine"]
    ]
    return {"kind": "shares", "mine": mine, "to_me": body["to_me"], "href": reverse("sharing:index")}


def _sources(widget, ctx) -> dict:
    from . import views

    rows = [
        {
            "label": str(r["label"]),
            "status": str(r["status"]),
            "ok": r["ok"],
            "measured": timezone.localtime(r["measured"]).date() if r["measured"] else None,
            "has_data": r["has_data"],
            "imported": _ago(r["imported"]),
        }
        for r in views._sources(widget, ctx)["rows"]
    ]
    return {"kind": "sources", "rows": rows, "href": reverse("sources:index")}


def _week_review(widget, ctx) -> dict:
    from . import views

    body = views._week_review(widget, ctx)
    return {
        "kind": "week_review",
        "first": body["first"],
        "last": body["last"],
        "watch": [str(f["text"]) for f in body["watch"]],
        "good": [str(f["text"]) for f in body["good"]],
    }


def _advice(widget, ctx) -> dict:
    from . import views

    return {"kind": "advice", **views._advice(widget, ctx)}


def _tasks(widget, ctx) -> dict:
    from . import tasks_widget

    found = tasks_widget.body(widget, ctx)
    lines = [{k: i[k] for k in ("title", "due", "overdue", "href")} for i in found["items"]]
    return {"kind": "tasks", **found, "items": lines}


def _meds_today(widget, ctx) -> dict:
    from meds import service
    from meds.models import SUPPLEMENT

    now = timezone.localtime()
    clock = now.strftime("%H:%M")
    lines = [
        {
            "uid": str(p["med"].uid),
            "slot": p["slot"],
            "label": p["label"],
            "dose": p["dose"],
            "supplement": p["med"].kind == SUPPLEMENT,
            "state": p["state"],
            "assumed": p["assumed"],
            "later": p["slot"] > clock,
        }
        for p in service.day_plan(ctx["subject_id"], now.date())
    ]
    return {"kind": "meds_today", "today": now.date(), "lines": lines, "href": reverse("meds:index")}


def _assistant_chat(widget, ctx) -> dict:
    from . import views

    return {"kind": "assistant_chat", **views._assistant_chat(widget, ctx)}


def _assistant_board(widget, ctx) -> dict:
    """The assistant's blocks with what they show: a value with its chart, the fields to enter values (ADR-0176)."""
    from . import views

    found = views._assistant_board(widget, ctx)
    blocks: list[dict] = []
    for index, block in enumerate(found.pop("blocks")):
        kind = block.get("type")
        if kind == "value":
            blocks.append({"type": "value", "body": _value({"s": {"code": block["code"], "days": 30}}, ctx)})
        elif kind == "entry" and _from_source(block["entry"], ctx):
            # a value a data source records (e.g. "drunk" from Garmin) is shown, not offered for entering
            blocks.append({"type": "value", "body": _value({"s": {"code": block["entry"], "days": 30}}, ctx)})
        elif kind == "entry":
            once = not block.get("keep") and block["entry"] != "illness"  # (acute complaints: a page of its own)
            if once and (found.get("answers") or {}).get(str(index)):
                continue  # entered: the block has done its work
            body = _quick_entry({"s": {"entry": block["entry"]}}, ctx)
            blocks.append(
                {
                    "type": "entry",
                    "index": index,
                    "once": once,
                    "title": str(body.pop("_title", "") or ""),
                    "body": body,
                }
            )
        elif kind == "ask":
            answers = found.get("answers") or {}
            blocks.append(
                {
                    "type": "ask",
                    "index": index,
                    **{
                        k: block.get(k) or default
                        for k, default in (("question", ""), ("answer", "text"), ("unit", ""))
                    },
                    "options": block.get("options") or [],
                    "answered": answers.get(str(index), ""),
                }
            )
        elif kind == "link":
            blocks.append({"type": "link", "label": block.get("label") or block["path"], "href": block["path"]})
        elif kind == "card":
            card = {
                "title": block.get("title", ""),
                "text": block.get("text", ""),
                "appointments": block.get("appointments"),
            }
            (shown,) = views._with_appointments(ctx["subject_id"], [card], found.get("removed"))
            blocks.append({"type": "card", **shown})
        elif kind == "text":
            blocks.append({"type": kind, "text": block.get("text", "")})
    found.pop("answers", None)
    found.pop("removed", None)
    return {"kind": "assistant_board", **found, "blocks": blocks}


def _weather(widget, ctx) -> dict:
    from . import glance

    return {"kind": "weather", **glance.weather(widget, ctx)}


def _calendar(widget, ctx) -> dict:
    from . import glance

    return {"kind": "calendar", **glance.calendar(widget, ctx)}


def _checkin(widget, ctx) -> dict:
    from . import views

    found = views._checkin(widget, ctx)
    scales = [
        {
            "key": s["q"].key,
            "text": str(s["q"].text),
            "low": str(s["q"].low),
            "high": str(s["q"].high),
            "examples": s["meta"]["examples"],
        }
        for s in found["scales"]
    ]
    course = widget["s"].get("course") or "none"
    today = _rated_today(ctx["subject_id"], widget["s"].get("scale")) if course != "none" else []
    return {
        "kind": "checkin",
        "scales": scales,
        "diary": reverse("mind:diary"),
        "course": course,
        "today": today,
        "note": widget["s"].get("note") is True,
        "_title": found.get("title"),
    }


def _rated_today(subject_id, key) -> list[dict]:
    """Today's moments of one slider of the diary: when, and the value given (request, 2026-12-21."""
    from mind import diary
    from mind.topics import MOMENT

    found = []
    for entry in diary.on_day(subject_id, timezone.localdate()):
        if entry["kind"] != MOMENT:
            continue
        for answer in entry["answers"]:
            value = answer.get("value")
            if answer.get("q") == key and isinstance(value, int) and not isinstance(value, bool):
                found.append({"at": entry["record"].occurred_at, "value": value})
    return found


def _from_source(entry: str, ctx) -> bool:
    """A single value (not a group like "body") that one of the person's data sources records (request, 2026-12-17."""
    from health.own import from_source

    return ":" in entry and bool(from_source(ctx["subject_id"], entry))


def _quick_entry(widget, ctx) -> dict:
    from health.units import label

    from . import views

    body = views._quick_entry(widget, ctx)
    return {
        "kind": "quick_entry",
        "entry": body["entry"],
        "fields": [{"code": code, "name": str(name), "unit": unit} for code, name, unit in body.get("fields", [])],
        "labs": [{"code": c.code, "name": c.name, "unit": label(c.unit)} for c in body.get("labs", [])],
        "missing": [str(m) for m in body.get("missing", [])],
        "profile": reverse("personal_settings"),
        "today": timezone.localdate(),
        "_title": body.get("title"),
    }


def _soreness(widget, ctx) -> dict:
    from health.soreness import payload

    return {"kind": "soreness", "map": payload(ctx["subject_id"])}


def _chart(widget, ctx) -> dict:
    from . import views

    board = widget["type"] == "board_chart"
    body = (views._board_chart if board else views._chart)(widget, ctx)
    if body.get("empty"):
        return {"kind": "chart_missing", "why": "board" if board else ("two" if body.get("two") else "choose")}
    foot = {"label": body["board"], "href": body["href"]} if board else None
    shown = {"kind": "chart", "chart": body["data"]["chart"], "periods": body["data"]["periods"], "foot": foot}
    return {**shown, "_title": body.get("title")}


def _hrv(widget, ctx) -> dict:
    from . import views

    body = views._hrv(widget, ctx)
    status = body.get("status")
    if not status:
        blank = {"name": None, "text": "", "attention": False, "together": None, "chart": None, "href": None}
        return {"kind": "hrv", **blank, "updating": bool(body.get("updating"))}
    return {
        "kind": "hrv",
        "name": str(status["name"]),
        "text": str(status["text"]),
        "attention": bool(status["attention"]),
        "together": str(body["together"]) if body.get("together") else None,
        "chart": body["data"]["chart"],
        "href": reverse("analysis:run", args=[status["run"].pk]),
        "updating": False,
    }


def _connections(widget, ctx) -> dict:
    from django.template.loader import render_to_string

    from . import views

    body = views._connections(widget, ctx)
    rows = [
        render_to_string("home/widgets/_connection.html", {"f": f}, request=ctx["request"]).strip()
        for f in body["rows"]
    ]
    return {"kind": "connections", "rows": rows, "updating": bool(body["updating"]), "href": reverse("analysis:index")}


def _analysis(widget, ctx) -> dict:
    from django.template.loader import render_to_string
    from django.utils import formats

    from . import views

    body = views._analysis(widget, ctx)
    if body.get("empty"):
        return {"kind": "analysis", "heading": None, "findings": [], "cards": [], "text": None, "href": None}
    run = body["run"]
    heading = f"{body['name']} · {formats.date_format(timezone.localtime(run.created_at), 'SHORT_DATE_FORMAT')}"
    if run.status != "done":
        heading += f" · {run.get_status_display()}"
    return {
        "kind": "analysis",
        "heading": heading,
        "findings": [
            render_to_string("analysis/_finding.html", {"f": f}, request=ctx["request"]).strip()
            for f in body.get("findings", [])
        ],
        "cards": [{"name": str(c["name"]), "text": str(c["text"])} for c in body.get("cards", [])],
        "text": str(body["text"]) if body.get("text") else None,
        "href": body["href"],
    }


BODIES = {
    "chart": _chart,
    "board_chart": _chart,
    "hrv": _hrv,
    "connections": _connections,
    "analysis": _analysis,
    "checkin": _checkin,
    "quick_entry": _quick_entry,
    "soreness": _soreness,
    "value": _value,
    "today": _today,
    "patterns": _patterns,
    "trends": _trends,
    "sleep_regularity": _sleep_regularity,
    "shares": _shares,
    "sources": _sources,
    "week_review": _week_review,
    "advice": _advice,
    "weather": _weather,
    "calendar": _calendar,
    "assistant_chat": _assistant_chat,
    "assistant_board": _assistant_board,
    "tasks": _tasks,
    "meds_today": _meds_today,
}


# the kinds of widgets the app shows itself; the others still live on the page of views.py
MOVED = tuple(BODIES)


def _ill(user) -> dict | None:
    from core.modules import active
    from illness.views import start_card

    return start_card(user.subject_id) if "illness" in active(user) else None


def _notices(subject_id, user) -> list[dict]:
    from careplan.service import packages_waiting
    from careplan.service import waiting as tasks_waiting
    from contacts.views import changed
    from planner.suggest import waiting

    found = [
        ("contacts", len(changed(subject_id)), reverse("contacts:index")),
        ("calendar", waiting(subject_id), reverse("planner:week")),
        ("modules", 0 if user.modules_chosen else 1, reverse("modules:index")),
        ("packages", 1 if packages_waiting(subject_id) else 0, reverse("modules:index")),
        ("tasks", tasks_waiting(subject_id), reverse("careplan:index")),
    ]
    return [{"kind": kind, "count": int(count), "href": href} for kind, count, href in found if count]


@router.get("/start", response=Start, operation_id="home_start")
def start(request):
    from core.rls import ensure_subject
    from health import review

    from . import views
    from . import widgets as W

    user = request.user
    greeting = views.greeting(user, timezone.localtime())
    blank: dict = {
        "greeting": greeting,
        "day_card": None,
        "statement": None,
        "notices": [],
        "columns": W.COLUMNS,
        "kinds": [],
        "options": None,
        "early": None,
        "ill": None,
        "news": None,
        "intro": False,
        "view_mode": reverse("view_mode"),
    }
    if user.accompanies:
        return {**blank, "professional": True, "fixed": True, "widgets": []}
    ensure_subject(user.subject_id)
    page = views.collect(request)
    ctx = page["ctx"]
    widgets = []
    on_phone = {wid: n for n, wid in enumerate(W.phone_order(page["layout"].widgets))}
    for widget in page["layout"].widgets:
        build = BODIES.get(widget["type"])
        body = build(widget, ctx) if build else {"kind": "pending"}
        title = body["name"] if body["kind"] == "value" else str(W.KINDS[widget["type"]].name)
        title = str(body.pop("_title", None) or title)  # some kinds are titled by what they ask or show
        place = {k: widget[k] for k in ("id", "type", "x", "y", "w", "h")}
        widgets.append(
            {**place, "phone": on_phone[widget["id"]], "title": title, "settings": widget["s"], "body": body}
        )
    statement = views._statement(ctx, page["fresh"])
    if not getattr(user, "acting_for", None):  # the assistant knows what its person sees (ADR-0180)
        from . import overview

        overview.remember(user, statement, page["fresh"], widgets, page["layout"].widgets, ctx)
    return {
        **blank,
        "professional": False,
        "day_card": review.day_card(user.subject_id, found=ctx["changes"]()),
        "statement": statement,
        "notices": _notices(user.subject_id, user),
        "fixed": page["simple"],
        "widgets": widgets,
        "options": None if page["simple"] else _options(page),
        "early": _early(user.subject_id),
        "ill": _ill(user),
        "news": _news(),
        "intro": request.COOKIES.get("kindly_nav_intro") != "1",
        "kinds": []
        if page["simple"]
        else [
            {"key": k.key, "name": str(k.name), "description": str(k.description), "min": k.min_size, "max": k.max_size}
            for k in W.KINDS.values()
        ],
    }


@router.post("/entry", response=Outcome, operation_id="home_entry")
def entry(request, data: EntryIn):
    """A value entered on the start page; stored like every manual entry."""
    from . import views

    post = QueryDict(mutable=True)
    post["entry"] = data.entry
    if data.day:
        post["day"] = data.day.isoformat()
    for code, value in data.values.items():
        post[code] = value
    if data.concept:
        post["concept"] = data.concept
    if data.value is not None:
        post["value"] = data.value
    saved = views.enter(request, post)
    if saved and data.board:  # the assistant's widget: the block is done, and the assistant sees what was entered
        from assistant.views import answered

        typed = [v for v in ([*data.values.values()] if data.values else [data.value or ""]) if v]
        answered(request.user.subject_id, data.board, ", ".join(typed) or "✓")
    return outcome(request)


def _options(page) -> dict:
    from . import views
    from . import widgets as W

    ctx = page["ctx"]
    found = views._options(page["choices"], ctx["concepts"], ctx["features"], ctx["subject_id"])

    def pairs(rows):
        return [{"value": str(value), "label": str(label)} for value, label in rows]

    return {
        "concepts": pairs(found["concepts"]),
        "features": [{"label": area, "choices": pairs(rows)} for area, rows in found["features"].items()],
        "scales": pairs(found["scales"]),
        "normal": pairs(found["normal"]),
        "runs": pairs(found["runs"]),
        "board_charts": pairs(found["board_charts"]),
        "entries": [{"label": str(group), "choices": pairs(rows)} for group, rows in found["entries"]],
        "illness_fields": pairs(found["illness_fields"]),
        "calendars": pairs(found["calendars"]),
        "task_places": pairs(found["task_places"]),
        "chart_kinds": pairs(views._chart_kinds()),
        "groups": pairs(views._groups()),
        "periods": list(W.PERIODS),
        "smoothing": list(W.SMOOTHING),
        "ma_windows": list(W.MA_WINDOWS),
    }


def _early(subject_id) -> dict | None:
    from django.utils.translation import gettext as _

    from . import views

    signs = views._early(subject_id)
    if not signs:
        return None
    return {
        "heading": _("Your entries changed together"),
        "signs": [str(sign) for sign in signs],
        "note": _(
            "This can have many reasons. If you know such phases: look at your own warning signs in the crisis plan, "
            "do something that helps you, or talk to someone. Only you see this hint."
        ),
        "crisis_plan": {"label": _("My crisis plan"), "href": reverse("mind:crisis")},
    }


def _news() -> dict | None:
    from django.conf import settings

    from .news import shown

    entries = shown() if settings.KINDLY_BETA else []
    return {"version": entries[0]["version"], "items": [str(i) for i in entries[0]["items"]]} if entries else None


def _arrangeable(request) -> None:
    """Only the detailed view of a person's own page is arranged here: the simple view is a fixed page (its widgets
    are not the stored ones), and the page of an account that accompanies others has not moved yet."""
    from ninja.errors import HttpError

    if request.user.accompanies or request.user.view_mode == "simple":
        raise HttpError(409, "this page is not arranged here")


class AdviceStarted(Schema):
    started: bool


@router.post("/advice", response=AdviceStarted, operation_id="home_advice")
def advice(request):
    """The morning analysis now, by hand (ADR-0172): at most three a day, never while one is running."""
    from django.utils.translation import get_language

    from assistant import morning
    from assistant.views import _ready, settings_of

    if not _ready(settings_of(request.user.subject_id)):
        return {"started": False}
    return {
        "started": morning.start(request.user.subject_id, by_hand=True, language=get_language() or "de") is not None
    }


class AppointmentsOut(Schema):
    refs: list[str]


@router.post("/advice/remove", response=Outcome, operation_id="home_advice_remove")
def advice_remove(request, data: AppointmentsOut):
    """The appointments a recommendation would leave out, removed from the person's calendar after they confirmed
    it in the app (ADR-0182)."""
    from . import views

    views.remove_appointments(request, data.refs[:8])
    return outcome(request)


@router.put("/layout", response=Layout, operation_id="home_layout")
def layout(request, data: Layout):
    """Places and sizes of all widgets; one left out is removed. The answer is the layout as stored: checked,
    without overlaps."""
    from . import views

    _arrangeable(request)
    stored = views.place(request, [place.dict() for place in data.widgets])
    return {"widgets": stored.widgets}


class PhoneOrder(Schema):
    ids: list[str]


@router.put("/phone-order", response=PhoneOrder, operation_id="home_phone_order")
def phone_order(request, data: PhoneOrder):
    """The order of the widgets on a phone, apart from their places on a big screen (request, 2026-12-18. The answer is
    the order as stored."""
    from . import views
    from . import widgets as W

    _arrangeable(request)
    stored = views.order_phone(request, data.ids)
    return {"ids": W.phone_order(stored.widgets)}


@router.post("/widgets", response=Added, operation_id="home_add_widget")
def add_widget(request, data: NewWidget):
    """A new widget of this kind, at the top of the page."""
    from ninja.errors import HttpError

    from . import views

    _arrangeable(request)
    added = views.put(request, data.type)
    if added is None:
        raise HttpError(404, "no such kind of widget")
    return {"id": added}


@router.put("/widgets/{wid}/settings", response=Added, operation_id="home_widget_settings")
def widget_settings(request, wid: str, data: SettingsIn):
    """The settings of one widget; only the keys of its kind count and every value is checked."""
    from ninja.errors import HttpError

    from . import views

    _arrangeable(request)
    if not views.configure(request, wid, data.settings):
        raise HttpError(404, "no such widget on your page")
    return {"id": wid}


class Tile(Schema):
    title: str
    text: str
    icon: str  # a name of the site's icon sprite
    href: str


class EntryTile(Tile):
    key: str  # what it notes (hubs.ENTRIES), "upload:<source>" for an upload
    today: str | None = None  # a daily routine noted today: the time of the last entry, "07:40"
    done: int | None = None  # medications: ticked off today …
    due: int | None = None  # … of due today
    last: str | None = None  # an upload: the day of its last import (ISO)


class EntryGroup(Schema):
    key: str
    title: str
    tiles: list[EntryTile]


class EntryHub(Schema):
    """ "+ Enter" (ADR-0166): the tiles in fixed groups (without headings up to 8 tiles), the most used of the last
    14 days on top (they stay in their group too), today's status of the daily routines."""

    grouped: bool
    groups: list[EntryGroup]  # the uploads are the last group
    recent: list[EntryTile]
    modules: str


class TopicsHub(Schema):
    tiles: list[Tile]
    modules: str


def _as_tiles(found) -> list[dict]:
    return [{"title": str(t["title"]), "text": str(t["text"]), "icon": t["icon"], "href": t["url"]} for t in found]


@router.get("/entry", response=EntryHub, operation_id="home_entry_hub")
def entry_hub(request):
    from . import hubs

    return {**hubs.entry_hub(request.user), "modules": reverse("modules:index")}


@router.get("/topics", response=TopicsHub, operation_id="home_topics_hub")
def topics_hub(request):
    from . import hubs

    return {"tiles": _as_tiles(hubs.theme_tiles(request.user)), "modules": reverse("modules:index")}


class ThemeEntry(Schema):
    label: str
    href: str


class Feeling(Schema):
    value: int
    label: str


class GoodOption(Schema):
    title: str
    text: str


class GoodToday(Schema):
    """What could do the person good today (Zielgruppen Z4): options with reasons; the own answer comes first."""

    feel: int | None
    feelings: list[Feeling]
    options: list[GoodOption]
    reasons: str  # from the person's data
    differs: bool  # how they feel and what the measurements say differ: the feeling counts first


class ThemeNumber(Schema):
    name: str
    href: str
    value: str  # the mean of the last four weeks
    before: str  # "↑ four weeks before: 6 h 50 min"; "" without
    line: str  # the weekly means of eight weeks as points of a small line; "" with too few weeks
    dots: list[list[float]]


class ThemeDone(Schema):
    icon: str
    day: str
    text: str


class ThemePage(Schema):
    title: str
    checkin: list[Scale]  # "How are you right now?" where the topic's entry is the diary
    diary: str
    entry: ThemeEntry | None
    good_today: GoodToday | None
    has_numbers: bool  # the topic has values to show
    numbers: list[ThemeNumber]
    recent: list[ThemeDone]
    tools: list[Tile]
    presets: list[ThemeEntry]


@router.get("/topics/{key}", response=ThemePage, operation_id="home_topic")
def topic(request, key: str):
    from ninja.errors import HttpError

    from . import hubs

    found = hubs.theme_data(request.user, key)
    if found is None:
        raise HttpError(404, "not a topic of yours")
    return found


class Looked(Schema):
    who: str
    ago: str  # how long ago, in words


class ShareShown(Schema):
    who: str
    role: str
    until: date | None
    areas: list[str]


class ContactShown(Schema):
    name: str
    organisation: str
    role: str
    in_crisis_plan: bool


class NoteTarget(Schema):
    share: int
    name: str


class NoteShown(Schema):
    id: int
    at: datetime
    text: str  # the beginning of the note


class People(Schema):
    """ "People": those who accompany the person and what they share with them (ADR-0059)."""

    accesses: list[Looked]
    shares: list[ShareShown]
    shares_more: int
    contacts: list[ContactShown]
    contacts_total: int
    received: int  # how many people share with this person
    proxy: bool  # may act for someone
    note_targets: list[NoteTarget]
    notes: list[NoteShown]
    sharing: str
    address_book: str
    shared_with_me: str


@router.get("/people", response=People, operation_id="home_people")
def people(request):
    from django.template.defaultfilters import truncatechars

    from . import hubs

    found = hubs.people_overview(request.user)
    return {
        "accesses": [{"who": a["who"], "ago": _ago(a["at"])} for a in found["accesses"]],
        "shares": [
            {
                "who": s["who"],
                "role": str(s["role"]),
                "until": timezone.localtime(s["until"]).date() if s["until"] else None,
                "areas": [str(a) for a in s["areas"]],
            }
            for s in found["shares"]
        ],
        "shares_more": found["shares_more"],
        "contacts": [
            {
                "name": c.name,
                "organisation": c.organisation or "",
                "role": str(c.get_role_display()),
                "in_crisis_plan": bool(c.in_crisis_plan),
            }
            for c in found["contacts"]
        ],
        "contacts_total": found["contacts_total"],
        "received": found["received"],
        "proxy": bool(found["proxy"]),
        "note_targets": [{"share": s.pk, "name": str(name)} for s, name in found["note_targets"]],
        "notes": [
            {"id": n["note"].pk, "at": n["at"], "text": truncatechars(n["text"], 120)} for n in found["my_notes"]
        ],
        "sharing": reverse("sharing:index"),
        "address_book": reverse("contacts:index"),
        "shared_with_me": reverse("care:index"),
    }
