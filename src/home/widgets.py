"""
The widgets of the start page (ADR-0024): what exists, how large it may be,
which settings it has, and how a layout is checked.

A layout is a list of widgets on a grid of 12 columns and rows of fixed
height: {"id", "type", "x", "y", "w", "h", "s": {settings}}. ``clean``
keeps only known types, settings the person may choose and sizes within
the limits, and moves widgets down until none overlaps another; the page
does the same while dragging, so what is stored is what was seen.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from django.utils.translation import gettext_lazy as _

COLUMNS = 12
MAX_ROWS = 200
MAX_WIDGETS = 30


@dataclass(frozen=True)
class Kind:
    key: str
    name: object
    description: object
    min_size: tuple  # (w, h)
    size: tuple  # default (w, h)
    max_size: tuple = (COLUMNS, 12)


# Every kind has a largest size (request, 2026-12-07: no taller or wider than its content can fill.
KINDS = {
    k.key: k
    for k in (
        Kind(
            "value",
            _("Value"),
            _("One value with a small chart, in words against your usual range."),
            (2, 2),
            (3, 2),
            (6, 4),
        ),
        Kind(
            "chart",
            _("Chart"),
            _(
                "Any chart: over time with moving averages and trend, X against Y, boxplot, "
                "distribution, calendar, patterns or table."
            ),
            (4, 3),
            (6, 4),
            (12, 10),
        ),
        Kind(
            "board_chart",
            _("Chart from an analysis tab"),
            _("A chart you made on one of your analysis tabs."),
            (4, 3),
            (6, 4),
            (12, 10),
        ),
        Kind(
            "connections",
            _("Connections"),
            _("The strongest connections %(brand)s found today."),
            (3, 2),
            (6, 4),
            (12, 6),
        ),
        Kind(
            "patterns",
            _("Striking patterns"),
            _("Values with a weekly rhythm, a change of level or a trend."),
            (3, 2),
            (6, 4),
            (12, 6),
        ),
        Kind(
            "trends", _("Trends"), _("The striking trends of the day or the trends you watch."), (3, 2), (6, 5), (12, 7)
        ),
        # key "hrv" kept for stored layouts; since ADR-0028 any value with a normal range
        Kind(
            "hrv",
            _("Normal range"),
            _("Night HRV, resting heart rate, sleep duration or AHI as a 7-day average in your own normal range."),
            (3, 3),
            (6, 4),
            (8, 5),
        ),
        Kind(
            "sleep_regularity",
            _("Sleep regularity"),
            _("The Sleep Regularity Index, overall and per month."),
            (3, 2),
            (4, 4),
            (6, 4),
        ),
        Kind(
            "analysis", _("Own analysis"), _("The result of an analysis you started yourself."), (3, 3), (6, 6), (12, 8)
        ),
        Kind(
            "shares",
            _("Shares and access"),
            _("Who may see your data and when they last looked; what others share with you."),
            (3, 3),
            (4, 4),
            (6, 5),
        ),
        Kind(
            "sources", _("Data sources"), _("Your connections and when they last brought data."), (3, 2), (4, 3), (6, 4)
        ),
        Kind(
            "week_review",
            _("Your week"),
            _("The last seven days against the week before: what went well, and one thing to keep an eye on."),
            (3, 3),
            (6, 3),
            (12, 5),
        ),
        Kind(
            "advice",
            _("Recommendations"),
            _("What the assistant recommends from its morning analysis: for today, this week or in general."),
            (3, 3),
            (6, 4),
            (12, 8),
        ),
        Kind(
            "assistant_chat",
            _("Chat with the assistant"),
            _("Ask the assistant right on the start page; its questions you answer with a tap."),
            (3, 4),
            (6, 6),
            (12, 10),
        ),
        Kind(
            "assistant_board",
            _("From your assistant"),
            _("What the assistant puts here for you: recommendations, reminders, a question to answer with a tap."),
            (3, 3),
            (6, 4),
            (12, 8),
        ),
        Kind(
            "meds_today",
            _("Medications today"),
            _("Today's planned medications and supplements to tick off with one tap; not those taken when needed."),
            (3, 2),
            (4, 3),
            (6, 6),
        ),
        Kind(
            "tasks",
            _("Tasks"),
            _("The newest open tasks of a space in ClickUp or a project in Todoist, what is due first on top."),
            (3, 3),
            (6, 4),
            (12, 8),
        ),
        Kind(
            "weather",
            _("Weather"),
            _("The forecast at your place for today and the next days: sky, temperature and what else you choose."),
            (2, 2),
            (4, 3),
            (12, 5),
        ),
        Kind(
            "calendar",
            _("Calendar"),
            _("Your appointments of the next days, from %(brand)s and your connected calendars."),
            (3, 3),
            (6, 4),
            (12, 8),
        ),
        Kind(
            "checkin",
            _("How are you?"),
            _("One diary slider per widget: mood, energy, tension, stress or pain, with examples for every step."),
            (3, 3),
            (4, 3),  # a third of the page: with a note and the day's course a quarter was cramped (request, 2026-12-22
            (6, 4),
        ),
        Kind(
            "soreness",
            _("Muscle soreness"),
            _("Tap on a stylised body where your muscles are sore; groups trained yesterday are marked."),
            (4, 5),
            (4, 6),
            (8, 10),
        ),
        Kind(
            "today",
            _("Today"),
            _("What is planned for today and what is due: entries of your calendar, reminders."),
            (3, 2),
            (6, 3),
            (12, 6),
        ),
        Kind(
            "quick_entry",
            _("Quick entry"),
            _("Enter a value right here: any value, body fat from tape or caliper, or a laboratory value."),
            (3, 3),
            (4, 4),
            (6, 4),
        ),
    )
}

# The start page of a professional account (ADR-0035): the people one
# accompanies instead of one's own data. ADR-0157: kinds made for the roles, none ranks people by a value (E7).
PRO_KINDS = {
    k.key: k
    for k in (
        Kind(
            "since",
            _("Since your last look"),
            _("Per person: new notes, unread messages, questionnaire results, diary days and documents."),
            (3, 2),
            (8, 4),
            (12, 10),
        ),
        Kind(
            "messages",
            _("Messages"),
            _("Conversations with unread messages, the last sentence, a link into the conversation."),
            (3, 2),
            (4, 4),
            (12, 8),
        ),
        Kind(
            "overview",
            _("Overview of all people"),
            _("One row per person with the values your role looks at first."),
            (6, 3),
            (12, 6),
            (12, 12),
        ),
        Kind(
            "quiet",
            _("Without new values"),
            _("People from whom nothing came for more than seven days, with the day."),
            (3, 2),
            (4, 3),
            (12, 6),
        ),
        Kind(
            "diary_week",
            _("Diary week"),
            _("One row per person, seven days: mood (mean) and the number of entries; tension when shared."),
            (6, 3),
            (12, 5),
            (12, 12),
        ),
        Kind(
            "use_week",
            _("Use and urge"),
            _("Per person: days with use in 7 and 28 days, days since the last use, drinks a week, the highest urge."),
            (6, 3),
            (12, 4),
            (12, 10),
        ),
        Kind(
            "glucose",
            _("Glucose"),
            _(
                "Per person: mean of 14 days, the lowest value, time in the person's own target "
                "range, days with sensor data."
            ),
            (6, 3),
            (12, 4),
            (12, 10),
        ),
        Kind(
            "bp_week",
            _("Blood pressure"),
            _("Per person: the 7-day average as one pair, the number of measurements, the last day."),
            (4, 2),
            (12, 4),
            (12, 10),
        ),
        Kind(
            "training_week",
            _("Training week"),
            _("Per person: sessions, minutes and training load of 7 days against the 4 weeks before."),
            (6, 3),
            (12, 4),
            (12, 10),
        ),
        Kind(
            "tasks",
            _("Suggested tasks"),
            _("Your suggestions to every person: waiting, accepted, declined."),
            (3, 2),
            (6, 4),
            (12, 8),
        ),
        Kind(
            "care_today",
            _("Today"),
            _(
                "One person: today's medication plan, the latest blood pressure, what was drunk "
                "today, and acting for them."
            ),
            (4, 2),
            (12, 4),
            (12, 8),
        ),
        Kind(
            "people",
            _("People I accompany"),
            _("Everyone who shares with you, with their latest data."),
            (3, 2),
            (4, 5),
            (12, 10),
        ),
        Kind(
            "notes",
            _("Outside the normal range"),
            _("People with values outside their normal range on the side that usually goes with strain."),
            (3, 2),
            (4, 4),
        ),
        Kind(
            "person", _("One person"), _("The values your role looks at first, for one person."), (3, 3), (4, 4), (6, 8)
        ),
        Kind(
            "updates",
            _("New and ending shares"),
            _("Shares of the last two weeks and those that end soon."),
            (3, 2),
            (4, 3),
        ),
    )
}
# what a relative account does not need (ADR-0153): no messages, no professional lists
RELATIVE_WITHOUT = {
    "messages",
    "notes",
    "updates",
    "overview",
    "tasks",
    "use_week",
    "glucose",
    "training_week",
    "diary_week",
    "people",
}


COURSES = ("none", "table", "chart")  # the day's course below a slider (checkin)


def pro_kinds(subject_id=None, user=None) -> dict:
    """A professional's widgets; the list of people outside their normal range only with the medical part
    "pro_alerts" (ADR-0106, ADR-0145): monitoring and ranking people for professionals has a likely medical
    purpose; glucose only with the part "glucose" (KINDLY_GLUCOSE)."""
    from core.medical import allowed

    subject_id = subject_id if subject_id is not None else getattr(user, "subject_id", None)
    found = dict(PRO_KINDS)
    if not allowed("pro_alerts", subject_id):
        found.pop("notes")
    if not allowed("glucose", subject_id):
        found.pop("glucose")
    if user is not None and getattr(user, "is_relative", False):
        found = {k: v for k, v in found.items() if k not in RELATIVE_WITHOUT}
    return found


def kinds_for(user) -> dict:
    return pro_kinds(user=user) if getattr(user, "accompanies", False) else KINDS


PERIODS = (30, 90, 180, 365)
CHART_KINDS = ("line", "scatter", "box", "hist", "calendar", "pattern", "table")
MA_WINDOWS = (3, 7, 14, 28, 56, 90)
GROUPS = ("period", "month", "week", "weekday")
TREND_SOURCES = ("striking", "mine")
SMOOTHING = (1, 3, 7, 14, 28)
ADVICE_HORIZONS = ("today", "week", "general")
BOARD_RENEW = (1, 2, 3, 6, 12, 24)  # hours, as assistant.rhythm.HOURS (a layer below; a test keeps them equal)
WEATHER_DAYS = (1, 3, 7)
WEATHER_SHOW = ("rain", "wind", "uv", "sun")  # besides sky and temperature (ADR-0173)
CALENDAR_DAYS = (1, 2, 3, 7)
CALENDAR_VIEWS = ("list", "timeline")
# the colours a calendar can have in the calendar widget (request, 2026-12-18, as in home.css (.cal-c0 to .cal-c7)
CALENDAR_COLOURS = ("own", "c0", "c1", "c2", "c3", "c4", "c5", "c6", "c7")
ENTRY_KINDS = ("body", "pressure", "tape", "caliper", "lab", "illness")  # besides any single value (ADR-0040)
ILLNESS_FIELDS_MOST = 3
ILLNESS_FIELDS_FIRST = ("runny", "sore_throat", "temperature")  # a cold, until the person chooses


def illness_fields() -> dict:
    """{key: label} of what the quick entry of acute complaints can ask: every symptom, and the temperature."""
    from django.utils.translation import gettext as _

    from illness.mappers import GROUPS

    found = {key: str(label) for _group, (_name, symptoms) in GROUPS.items() for key, label in symptoms.items()}
    found["temperature"] = _("Temperature")
    return found


_ID = re.compile(r"w\d{1,6}")


def _int(value, low, high, default):
    return value if isinstance(value, int) and not isinstance(value, bool) and low <= value <= high else default


def _clamp(value, low, high, default):
    """A whole number pulled into its range; anything else: the default."""
    if not isinstance(value, int) or isinstance(value, bool):
        return default
    return max(low, min(high, value))


def clean_settings(kind: str, raw, choices: dict) -> dict:
    """Only what the person may choose: ``choices`` holds the concept codes
    with data ("concepts"), the feature codes ("features") and the own tabs
    with their charts ("boards": {id: [chart ids]})."""
    raw = raw if isinstance(raw, dict) else {}
    if kind == "value":
        code = (
            raw.get("code") if raw.get("code") in choices["concepts"] else (next(iter(choices["default_values"]), None))
        )
        return {"code": code, "days": raw.get("days") if raw.get("days") in PERIODS else 90}
    if kind == "chart":
        codes = [c for c in dict.fromkeys(raw.get("codes") or []) if c in choices["features"]][:4]
        if not codes:
            codes = [c for c in choices["default_chart"] if c in choices["features"]][:2]
        ma = raw.get("ma") if isinstance(raw.get("ma"), list) else []
        return {
            "kind": raw.get("kind") if raw.get("kind") in CHART_KINDS else "line",
            "codes": codes,
            "days": raw.get("days") if raw.get("days") in PERIODS else 90,
            "smooth": raw.get("smooth") if raw.get("smooth") in SMOOTHING else 7,
            "ma": sorted({w for w in ma if w in MA_WINDOWS and not isinstance(w, bool)})[:2],
            "trend": raw.get("trend") is True,
            "curve": raw.get("curve") is True,
            "group": raw.get("group") if raw.get("group") in GROUPS else "weekday",
            "lag": _int(raw.get("lag"), 0, 3, 0),
            "sums": raw.get("sums") is True,
        }
    if kind == "checkin":
        scales = choices.get("scales") or ["general.mood"]
        return {
            "scale": raw.get("scale") if raw.get("scale") in scales else scales[0],
            # today's entries of the slider below it (request, 2026-12-21: none, as a table or a small chart
            "course": raw.get("course") if raw.get("course") in COURSES else "none",
            "note": raw.get("note") is True,  # a free text field below the slider (request, 2026-12-21
        }
    if kind == "hrv":
        codes = choices.get("normal", [])
        return {"code": raw.get("code") if raw.get("code") in codes else (codes[0] if codes else None)}
    if kind == "trends":
        return {
            "source": raw.get("source") if raw.get("source") in TREND_SOURCES else "striking",
            "count": _int(raw.get("count"), 1, 6, 3),
        }
    if kind == "analysis":
        runs = choices.get("runs", [])
        return {"run": raw.get("run") if raw.get("run") in runs else (runs[0] if runs else None)}
    if kind == "board_chart":
        board, chart = raw.get("board"), raw.get("chart")
        boards = choices["boards"]
        if board not in boards:
            board = next(iter(boards), None)
        charts = boards.get(board, [])
        return {"board": board, "chart": chart if chart in charts else (charts[0] if charts else None)}
    if kind in ("connections", "patterns"):
        return {"count": _int(raw.get("count"), 1, 6, 3)}
    if kind == "quick_entry":
        entry = raw.get("entry")
        entry = entry if entry in ENTRY_KINDS or entry in choices.get("entries", ()) else "body"
        if entry != "illness":
            return {"entry": entry}
        # acute complaints: up to three fields of the person's choice (request, 2026-12-12
        fields = raw.get("fields") if isinstance(raw.get("fields"), list) else []
        fields = [f for f in dict.fromkeys(fields) if f in illness_fields()][:ILLNESS_FIELDS_MOST]
        return {"entry": entry, "fields": fields or list(ILLNESS_FIELDS_FIRST)}
    if kind == "assistant_board":  # every how many hours the assistant looks at it (request, 2026-12-17
        renew = raw.get("renew")
        return {"renew": renew if renew in BOARD_RENEW and not isinstance(renew, bool) else 24}
    if kind == "advice":  # one horizon per widget; for another, another widget (request, 2026-12-13
        return {"horizon": raw.get("horizon") if raw.get("horizon") in ADVICE_HORIZONS else "today"}
    if kind == "tasks":
        offered = choices.get("task_places", ())
        place = raw.get("place") if raw.get("place") in offered else (offered[0] if offered else "")
        return {"place": place, "count": _int(raw.get("count"), 3, 15, 6)}
    if kind == "weather":
        show = raw.get("show") if isinstance(raw.get("show"), list) else ["rain", "uv"]
        return {
            "days": raw.get("days") if raw.get("days") in WEATHER_DAYS else 3,
            "show": [k for k in WEATHER_SHOW if k in show],
        }
    if kind == "calendar":
        skip = raw.get("skip") if isinstance(raw.get("skip"), list) else []
        colours = raw.get("colours") if isinstance(raw.get("colours"), dict) else {}
        known = set(choices.get("calendars", ()))
        return {
            "days": raw.get("days") if raw.get("days") in CALENDAR_DAYS else 3,
            "view": raw.get("view") if raw.get("view") in CALENDAR_VIEWS else "list",  # a list, or hours as in Outlook
            "own": raw.get("own") is not False,  # the entries made in kindly; on until switched off
            # each calendar by itself (request, 2026-12-18; new calendars show
            "skip": [c for c in dict.fromkeys(skip) if c in known],
            # a colour of the person's choice per calendar ("own": kindly's entries); the others keep theirs
            "colours": {str(k): v for k, v in colours.items() if (k in known or k == "own") and v in CALENDAR_COLOURS},
        }
    if kind == "people":
        return {"count": _int(raw.get("count"), 1, 30, 8)}
    if kind in ("person", "care_today"):
        shares = choices.get("shares", [])
        return {"share": raw.get("share") if raw.get("share") in shares else (shares[0] if shares else None)}
    return {}


def _overlaps(a, b) -> bool:
    return (
        a["x"] < b["x"] + b["w"] and b["x"] < a["x"] + a["w"] and a["y"] < b["y"] + b["h"] and b["y"] < a["y"] + a["h"]
    )


def resolve(widgets: list, first=None) -> list:
    """No widget overlaps another: ``first`` (just moved) keeps its place, the others move down as far as needed
    (the same rule as the page). Nothing floats up: a gap the person leaves stays (request, 2026-12-13: "im Raster
    freier verteilen, sodass ich bewusst Lücken lassen kann")."""
    order = sorted(widgets, key=lambda w: (w is not first, w["y"], w["x"]))
    placed = []
    for widget in order:
        while any(_overlaps(widget, other) for other in placed):
            widget["y"] += 1
        placed.append(widget)
    return sorted(placed, key=lambda w: (w["y"], w["x"]))


def clean(widgets, choices: dict, kinds: dict | None = None) -> list:
    kinds = kinds or KINDS
    result, seen = [], set()
    for number, raw in enumerate((widgets if isinstance(widgets, list) else [])[:MAX_WIDGETS], start=1):
        if not isinstance(raw, dict) or raw.get("type") not in kinds:
            continue
        kind = kinds[raw["type"]]
        wid = raw.get("id") if isinstance(raw.get("id"), str) and _ID.fullmatch(raw["id"]) else f"w{number}"
        while wid in seen:
            wid = f"w{int(wid[1:]) + 100}"
        seen.add(wid)
        w = _clamp(raw.get("w"), kind.min_size[0], kind.max_size[0], kind.size[0])
        h = _clamp(raw.get("h"), kind.min_size[1], kind.max_size[1], kind.size[1])
        x = _clamp(raw.get("x"), 0, COLUMNS - w, 0)
        y = _clamp(raw.get("y"), 0, MAX_ROWS, 0)
        result.append(
            {
                "id": wid,
                "type": kind.key,
                "x": x,
                "y": y,
                "w": w,
                "h": h,
                "s": clean_settings(kind.key, raw.get("s"), choices),
                # the place on a phone, once the person set an order there (request, 2026-12-18
                **({"m": raw["m"]} if type(raw.get("m")) is int and 0 <= raw["m"] < MAX_WIDGETS else {}),
            }
        )
    placed = resolve(result)
    top = min((w["y"] for w in placed), default=0)  # gaps between stay; empty rows above everything do not
    return [{**w, "y": w["y"] - top} for w in placed]


def phone_order(widgets: list) -> list[str]:
    """The widgets on a phone, one below the other (request, 2026-12-18: "die Reihenfolge der Widgets festlegen, getrennt
    von der Aufteilung in der Desktopversion"): in the order the person set there, else as on the big screen (by row,
    then column); one added later comes after those placed."""
    ranked = sorted(widgets, key=lambda w: (w.get("m", MAX_WIDGETS), w["y"], w["x"]))
    return [w["id"] for w in ranked]


def set_phone_order(widgets: list, ids: list) -> list:
    """The order on a phone as the person set it; widgets not named follow in their order."""
    named = [i for i in dict.fromkeys(ids) if isinstance(i, str)]
    known = {w["id"] for w in widgets}
    order = [i for i in named if i in known]
    order += [i for i in phone_order(widgets) if i not in order]
    place = {wid: n for n, wid in enumerate(order)}
    return [{**w, "m": place[w["id"]]} for w in widgets]


def add(widgets: list, kind_key: str, choices: dict, kinds: dict | None = None) -> list:
    """A new widget of this kind at the top, at its default size, the others
    moved down: the person sees at once what was added (usability, Ben
    2026-12-07; it used to land below everything, out of sight)."""
    kinds = kinds or KINDS
    kind = kinds[kind_key]
    number = max((int(w["id"][1:]) for w in widgets if w.get("id", "w")[1:].isdigit()), default=0) + 1
    moved = [{**w, "y": w["y"] + kind.size[1]} for w in widgets]
    new = {
        "id": f"w{number}",
        "type": kind.key,
        "x": 0,
        "y": 0,
        "w": kind.size[0],
        "h": kind.size[1],
        "s": _first_settings(kind.key, widgets),
    }
    return clean([new, *moved], choices, kinds)


def _first_settings(kind_key: str, widgets: list) -> dict:
    """A second widget of a kind starts where the first is not (request, 2026-12-13: a second "Recommendations" looked
    like the first, as if it could be added only once): the next period not on the page yet."""
    if kind_key == "advice":
        shown = {(w.get("s") or {}).get("horizon") for w in widgets if w.get("type") == "advice"}
        return {"horizon": next((h for h in ADVICE_HORIZONS if h not in shown), "today")}
    return {}


def newest(widgets: list) -> str | None:
    numbers = [int(w["id"][1:]) for w in widgets if w.get("id", "w")[1:].isdigit()]
    return f"w{max(numbers)}" if numbers else None


def add_on_top(widgets: list, kind_key: str, choices: dict) -> list:
    """A widget across the top, everything else moved down by its height."""
    kind = KINDS[kind_key]
    number = max((int(w["id"][1:]) for w in widgets if w.get("id", "w")[1:].isdigit()), default=0) + 1
    moved = [{**w, "y": w["y"] + kind.size[1]} for w in widgets]
    new = {"id": f"w{number}", "type": kind.key, "x": 0, "y": 0, "w": kind.size[0], "h": kind.size[1], "s": {}}
    return clean([new, *moved], choices)


KEY_VALUES = ("loinc:93832-4", "loinc:40443-4", "kindly:hrv.night_rmssd", "loinc:41950-7")


def defaults(choices: dict) -> list:
    """The start page before the person changes it."""
    widgets, x, number = [], 0, 1
    for code in [c for c in KEY_VALUES if c in choices["concepts"]][:4]:
        widgets.append({"id": f"w{number}", "type": "value", "x": x, "y": 0, "w": 3, "h": 2, "s": {"code": code}})
        x += 3
        number += 1
    # ADR-0071: the quick entry only for people who chose to watch their weight or food (Nutrition)
    head = (
        [("chart", 0, 2, 8, 4), ("quick_entry", 8, 2, 4, 4)] if choices.get("quick_entry") else [("chart", 0, 2, 12, 4)]
    )
    plan = [
        *head,
        ("connections", 0, 6, 6, 4),
        ("trends", 6, 6, 6, 4),
        ("patterns", 0, 10, 6, 4),
        ("hrv", 6, 10, 6, 4),
        ("sources", 0, 14, 6, 3),
        ("shares", 6, 14, 6, 3),
        ("week_review", 0, 17, 12, 3),
    ]
    # the values with a normal range, from the stored values (the analysis features may not exist yet for a new person)
    from analysis.recipes import NORMAL_VALUES

    normal = choices.get("normal") or [c for c in choices["concepts"] if f"obs:{c}" in {v[0] for v in NORMAL_VALUES}]
    if not normal:  # no normal range: the patterns take the whole row
        plan = [(k, 0, y, 12, h) if k == "patterns" else (k, x, y, w, h) for k, x, y, w, h in plan if k != "hrv"]
    if choices.get("soreness"):  # ADR-0081: the body map for people who chose Training
        plan.append(("soreness", 0, 17, 4, 5))
    for kind, px, py, pw, ph in plan:
        widgets.append({"id": f"w{number}", "type": kind, "x": px, "y": py, "w": pw, "h": ph, "s": {}})
        number += 1
    return clean(widgets, choices)


def split_checkins(widgets: list, choices: dict) -> list:
    """A former widget with all sliders becomes one widget per slider, in its place."""
    scales = (choices.get("scales") or ["general.mood"])[:3]
    found, number = [], max((int(w["id"][1:]) for w in widgets if str(w.get("id", "w"))[1:].isdigit()), default=0)
    for w in widgets:
        if w.get("type") != "checkin" or (w.get("s") or {}).get("scale"):
            found.append(w)
            continue
        found += [
            {
                "id": w["id"],
                "type": "checkin",
                "x": w.get("x", 0),
                "y": w.get("y", 0),
                "w": max(3, min(w.get("w", 3), 6)),
                "h": 3,
                "s": {"scale": scales[0]},
            }
        ]
        for i, key in enumerate(scales[1:], start=1):
            number += 1
            found.append(
                {
                    "id": f"w{number}",
                    "type": "checkin",
                    "x": w.get("x", 0),
                    "y": w.get("y", 0) + 3 * i,
                    "w": max(3, min(w.get("w", 3), 6)),
                    "h": 3,
                    "s": {"scale": key},
                }
            )
    return clean(found, choices)


def simple_defaults(choices: dict) -> list:
    """The start page of the simple view (ADR-0047): fixed, calm, the same
    for everyone: today, how one feels, up to four values, entering a value
    (with Nutrition on)."""
    widgets = [{"id": "w1", "type": "today", "x": 0, "y": 0, "w": 6, "h": 4, "s": {}}]
    for i, key in enumerate((choices.get("scales") or ["general.mood"])[:2]):  # one slider per widget
        widgets.append({"id": f"w2{i}", "type": "checkin", "x": 6 + 3 * i, "y": 0, "w": 3, "h": 4, "s": {"scale": key}})
    x, number = 0, 3
    for code in [c for c in KEY_VALUES if c in choices["concepts"]][:4]:
        widgets.append({"id": f"w{number}", "type": "value", "x": x, "y": 4, "w": 3, "h": 2, "s": {"code": code}})
        x, number = x + 3, number + 1
    if choices.get("quick_entry"):  # ADR-0071: only with Nutrition switched on
        widgets.append({"id": f"w{number}", "type": "quick_entry", "x": 0, "y": 6, "w": 6, "h": 3, "s": {}})
    return clean(widgets, choices)


# The start page every professional had before the register of the roles (ADR-0035): a stored layout equal to it
# counts as never changed and gets the role's (AP3).
OLD_PRO_DEFAULT = [("overview", 0, 0, 12, 5), ("people", 0, 5, 4, 5), ("notes", 4, 5, 4, 4), ("updates", 8, 5, 4, 3)]


def pro_plan(user=None, kinds: dict | None = None) -> list:
    """The role's start page (sharing/roles.py): its rows, each as high as its highest widget; a widget the account
    may not have (no glucose without the switch) is left out, the row's others widen to fill it."""
    from sharing import roles

    kinds = kinds if kinds is not None else pro_kinds(user=user)
    view = roles.of(user) if user is not None else roles.view_of("other")
    plan = view.widgets
    if "glucose" not in kinds and view.extra.get("without_glucose"):
        plan = view.extra["without_glucose"]
    found, y = [], 0
    for row in plan:
        # (kind, width) or (kind, width, height): a role may make a widget lower than its kind's default
        row = [(k, w, h[0] if h else kinds[k].size[1]) for k, w, *h in row if k in kinds]
        if not row:
            continue
        spare = 12 - sum(w for _k, w, _h in row)
        x = 0
        for n, (k, w, h) in enumerate(row):
            w = w + (spare if n == len(row) - 1 else 0)
            found.append((k, x, y, w, max(h, kinds[k].min_size[1])))
            x += w
        y += max(max(h, kinds[k].min_size[1]) for k, _w, h in row)
    return found


def pro_defaults(choices: dict, user=None) -> list:
    """A professional's start page before they change it (ADR-0035, ADR-0157)."""
    kinds = pro_kinds(user=user) if user is not None else pro_kinds()
    widgets = [
        {"id": f"w{n}", "type": k, "x": x, "y": y, "w": w, "h": h, "s": {}}
        for n, (k, x, y, w, h) in enumerate(pro_plan(user, kinds), start=1)
    ]
    shares = choices.get("shares", [])
    if len(shares) > 1 and any(w["type"] == "care_today" for w in widgets):
        # a caring relative of several people: "today" for each of them, one below the other (5.13)
        first = next(w for w in widgets if w["type"] == "care_today")
        extra = [
            {**first, "id": f"w{100 + n}", "y": first["y"] + first["h"] * n, "s": {"share": pk}}
            for n, pk in enumerate(shares[1:], start=1)
        ]
        first["s"] = {"share": shares[0]}
        widgets = [first, *extra, *({**w, "y": w["y"] + first["h"] * len(extra)} for w in widgets if w is not first)]
    return clean(widgets, choices, kinds)


def is_old_pro_default(widgets) -> bool:
    plain = [(w.get("type"), w.get("x"), w.get("y"), w.get("w"), w.get("h")) for w in widgets or []]
    return plain == OLD_PRO_DEFAULT or plain == [p for p in OLD_PRO_DEFAULT if p[0] != "notes"]
