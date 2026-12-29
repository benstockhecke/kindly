"""
The morning analysis (ADR-0172, request, 2026-12-13: every morning, shortly after the person got up, the assistant looks
at the recent data and writes a few recommendations for today, the week and in general. The start page shows the
newest in the widget "Recommendations"; the person switches it on and sets it up in the assistant settings.

When: after waking, as soon as last night's sleep has come in from the watch (an observation of the sleep duration
ending today), and at the latest at the time set; or simply at a fixed time. The assistant process looks every minute
(``schedule``): it may see the settings of exactly the people who switched it on (policy ``worker_morning``) and
starts the analysis as a waiting message of kind "morning", which it then answers like a chat message (service).

The result is a message that never shows in the chat: {"advice": {"today": [...], "week": [...], "general": [...]}},
encrypted like every message.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, time, timedelta

from django.utils import timezone

from .crypto import seal, unseal
from .models import CONSENT_VERSION, AssistantSettings, Message

logger = logging.getLogger("kindly.assistant")

KIND = "morning"
HORIZONS = ("today", "week", "general")
WAKE, FIXED = "wake", "time"
DEFAULT = {"on": False, "when": WAKE, "time": "09:00", "horizons": list(HORIZONS)}
EARLIEST = time(4, 0)  # a night that ended before is not this morning's
AFTER_WAKING = timedelta(minutes=10)  # "kurz nach dem Aufstehen"
SLEEP = "loinc:93832-4"
PER_DAY = 3  # analyses a day, the ones started by hand included
MOST_ITEMS = 3
MOST_WORDS = 400  # characters of one recommendation
SHOWN_DAYS = 7  # an older analysis is no longer shown
_TIME = re.compile(r"([01]\d|2[0-3]):[0-5]\d")


def config(row: AssistantSettings | None) -> dict:
    """The person's settings for the morning analysis, every key present and valid."""
    raw = (row.morning if row is not None else None) or {}
    found = dict(DEFAULT)
    found["on"] = raw.get("on") is True
    if raw.get("when") in (WAKE, FIXED):
        found["when"] = raw["when"]
    if isinstance(raw.get("time"), str) and _TIME.fullmatch(raw["time"]):
        found["time"] = raw["time"]
    horizons = [h for h in HORIZONS if h in (raw.get("horizons") or [])]
    found["horizons"] = horizons or list(HORIZONS)
    return found


def cleaned(post) -> dict:
    """The settings from the form on the settings page."""
    return config(
        AssistantSettings(
            morning={
                "on": post.get("morning") == "on",
                "when": post.get("morning_when"),
                "time": post.get("morning_time"),
                "horizons": post.getlist("morning_horizon"),
            }
        )
    )


def _local_now(subject_id) -> datetime:
    from core.profile import zone

    return timezone.now().astimezone(zone(subject_id))


def _today(subject_id, now: datetime):
    start = datetime.combine(now.date(), time.min, tzinfo=now.tzinfo)
    return Message.objects.filter(subject_id=subject_id, kind=KIND, created_at__gte=start)


def woke(subject_id, now: datetime) -> datetime | None:
    """When the person got up this morning, from last night's sleep as the watch reported it (its end); None while
    it has not come in. A night without an end time counts from the moment it is there."""
    from health.models import Observation

    ends = list(
        Observation.objects.filter(subject_id=subject_id, concept_id=SLEEP, day=now.date()).values_list(
            "end", flat=True
        )
    )
    if not ends:
        return None
    known = [e for e in ends if e is not None]
    return max(known) if known else datetime.combine(now.date(), EARLIEST, tzinfo=now.tzinfo)


def has_sleep(subject_id) -> bool:
    """Whether nights come in from a watch or an app (the last two weeks): then waking can be recognised."""
    from health.models import Observation

    since = timezone.localdate() - timedelta(days=14)
    return Observation.objects.filter(subject_id=subject_id, concept_id=SLEEP, day__gte=since).exists()


def due(row: AssistantSettings, now: datetime) -> bool:
    """Whether this morning's analysis should start now (``now`` in the person's zone)."""
    found = config(row)
    if not found["on"] or not row.key_set or row.key_status == "rejected" or row.consent_version != CONSENT_VERSION:
        return False
    if _today(row.subject_id, now).exists():
        return False  # once a morning; by hand counts too
    at = datetime.combine(now.date(), time.fromisoformat(found["time"]), tzinfo=now.tzinfo)
    if now >= at:
        return True  # the time set, or the latest time after waking
    if found["when"] != WAKE or now.time() < EARLIEST:
        return False
    got_up = woke(row.subject_id, now)
    return got_up is not None and now >= got_up + AFTER_WAKING


def start(subject_id, *, by_hand: bool = False, language: str = "de") -> Message | None:
    """A waiting morning analysis; None while one is running or the day's analyses are used up."""
    now = _local_now(subject_id)
    if Message.objects.filter(subject_id=subject_id, status__in=[Message.PENDING, Message.RUNNING]).exists():
        return None
    if _today(subject_id, now).count() >= PER_DAY:
        return None
    reply = Message(subject_id=subject_id, role=Message.ASSISTANT, kind=KIND, status=Message.PENDING, seen=True)
    reply.box = seal(reply, {"language": language, "by_hand": by_hand})
    reply.save()
    return reply


def schedule() -> int:
    """Start the morning analyses that are due (the assistant process, every minute)."""
    from core.rls import subject_context

    started = 0
    # across people: the database shows the worker only the settings of people who switched it on
    for subject_id in AssistantSettings.objects.filter(morning__on=True).values_list("subject_id", flat=True):
        try:
            with subject_context(subject_id):
                row = AssistantSettings.objects.filter(subject_id=subject_id).first()
                if row is not None and due(row, _local_now(subject_id)):
                    started += start(subject_id, language=(row.morning or {}).get("language", "de")) is not None
        except Exception as error:  # noqa: BLE001 - one person's trouble never stops the others' mornings
            logger.warning("morning analysis not started: %s", type(error).__name__)
    return started


# --- The answer ----------------------------------------------------------------------------------------------


def task(row: AssistantSettings) -> str:
    """The instruction for this turn: the horizons asked for, the last recommendations for continuity."""
    wanted = config(row)["horizons"]
    names = {"today": "today", "week": "this week", "general": "in general (lasting habits)"}
    earlier = latest(row.subject_id)
    before = ""
    if earlier:
        before = (
            "\nYour recommendations of the last analysis (keep week and general steady unless the data changed; "
            "never repeat today's word for word):\n"
            + "\n".join(
                f"{h}: " + " | ".join(f"{i['title']}: {i['text']}" for i in items(earlier["advice"], h)) for h in wanted
            )
        )
    return MORNING + "\nAsked for: " + ", ".join(f'"{h}" ({names[h]})' for h in wanted) + "." + before + week(row)


WEEK = """
The person gave you full rights in their calendar: plan the coming week now, before you answer. Look at the next 7 \
days (get_calendar from today for 7 days; find_free_times). Enter what is missing and really helps for that week, \
fitted to how the person is now (e.g. the trainings of the week in free time or a sport block, a walk, rest after a \
full day, time to prepare a doctor's appointment); change kindly's own entries that no longer fit (an appointment \
moved onto them, illness, a bad night: lighter, shorter or later) with change_entry; remove those that no longer make \
sense. Nothing when the week already fits; never more than helps. kindly tells the person what you changed."""


def week(row: AssistantSettings) -> str:
    """With full rights in the calendar (request, 2026-12-17: the morning analysis plans the week ahead."""
    from .actions import auto
    from .calendars import OWN, of_person

    if "calendar" not in (row.areas or []) or not auto(row.subject_id) or not of_person(row.subject_id).may_write(OWN):
        return ""
    return WEEK


MORNING = """This turn is the morning analysis, shortly after the person got up: the person asks you for it as they \
would in this chat, and you have everything you have here (the conversation so far, your memory, all areas they \
allowed). Look at the person's recent data first (list_data, get_values, get_analyses; last night's sleep, vital signs \
and how they lie in the usual range, notes on illness or mood where allowed, the last days, the trend of the weeks; \
with the areas appointments and tasks also the calendar of today and the coming days), at your memory and at what was said in the chat. \
What the person decided in the chat comes before the calendar. What get_calendar lists as template_only is an ideal \
plan, not what the person does: never build a recommendation on it as if it happened. Then give \
concrete, personal recommendations, warm and without greeting formulas, built on what you saw. Each one has a \
"title": what to do, at most 6 words, readable at a glance ("Yoga heute ausfallen lassen"); and a "text": why, one \
sentence of at most 25 words, naming the value when it helps. Whenever a recommendation (today or this week) is to \
leave out an appointment of today or of the next 7 days altogether, also when the person is to call it off (never to \
shorten or move it), add "appointments": the "ref" of that calendar entry and the refs of the entries that are only \
the way there and back for it, each with "removable": true in get_calendar; kindly then offers the person a button to \
remove them from the calendar. Without a ref the button is missing: look the entry up in get_calendar first. At most 3 per horizon, fewer is better; for a horizon \
with nothing sensible to say, give an empty list. If something should stand on the person's start page today (the one \
thing that matters most, or a question whose answer would change your advice), look at your widget too: if it still fits, \
keep it with keep_board; if not, build it anew with set_board: keep what still holds, leave out what is past \
(yesterday's "tomorrow", done things, a field to enter whose reason is gone or whose last values were unremarkable), never repeat a recommendation there; take off your widget every card your \
recommendations now say. Also give \
"planning", for the person's time management (an advisor planning their days asks kindly, ADR-0191; it never sees \
the data, only this): "energy" of today ("low", "medium" or "high"); "limits": what the plan of today and the next \
days must respect, each {"text": one short sentence, "why": the reason in a few plain words, "hard": true only \
for a firm health limit (ill, a doctor's restriction, sleep far too short, clearly overloaded), "until": "YYYY-MM-DD" \
or ""}; "wishes": what should find room, each {"text": "...", "why": "...", "minutes": 10-180, "when": "morning", \
"midday", "evening" or "any"}; "sleep": {"bed_by": "HH:MM", \
"up": "HH:MM"} for tonight, or {}. Plain words, no values, no diagnoses. Answer with nothing but this JSON:
{"today": [{"title": "...", "text": "...", "appointments": ["..."]}], "week": [...], "general": [...],
 "planning": {"energy": "medium", "limits": [], "wishes": [], "sleep": {}}}"""


ENERGY = ("low", "medium", "high")
WHEN = ("morning", "midday", "evening", "any")


def planning(text: str) -> dict:
    """The part for the time advisor (ADR-0191) from the model's answer, checked; {} without one."""
    from core.answers import parse_json

    from .foreign import INVISIBLE

    found = parse_json(text or "")
    raw = found.get("planning") if isinstance(found, dict) else None
    if not isinstance(raw, dict):
        return {}

    def line(value, most=200) -> str:
        return INVISIBLE.sub("", str(value or "")).strip()[:most]

    limits = []
    for item in raw.get("limits") or []:
        if isinstance(item, dict) and line(item.get("text")):
            until = line(item.get("until"), 10)
            limits.append(
                {
                    "text": line(item.get("text")),
                    "hard": item.get("hard") is True,
                    "until": until if re.fullmatch(r"\d{4}-\d{2}-\d{2}", until) else "",
                    # why, kept with it: later the assistant says why, instead of guessing (request, 2026-12-18
                    **({"why": line(item.get("why"), 120)} if line(item.get("why"), 120) else {}),
                }
            )
    wishes = []
    for item in raw.get("wishes") or []:
        if isinstance(item, dict) and line(item.get("text")):
            try:
                minutes = max(10, min(int(item.get("minutes") or 30), 180))
            except (TypeError, ValueError):
                minutes = 30
            when = item.get("when") if item.get("when") in WHEN else "any"
            why = line(item.get("why"), 120)
            wishes.append(
                {"text": line(item.get("text")), "minutes": minutes, "when": when, **({"why": why} if why else {})}
            )
    sleep = raw.get("sleep") if isinstance(raw.get("sleep"), dict) else {}
    sleep = {k: sleep[k] for k in ("bed_by", "up") if isinstance(sleep.get(k), str) and _TIME.fullmatch(sleep[k])}
    return {
        "energy": raw.get("energy") if raw.get("energy") in ENERGY else "",
        "limits": limits[:6],
        "wishes": wishes[:6],
        "sleep": sleep if len(sleep) == 2 else {},
    }


def latest_planning(subject_id) -> dict | None:
    """The planning part of the newest analysis of the last days, with when it was made."""
    found, box = _newest(subject_id)
    if found is None or not box.get("planning"):
        return None
    return {**box["planning"], "made_at": found.updated_at}


def parse(text: str, row: AssistantSettings) -> dict | None:
    """The recommendations from the model's answer, or None if it gave none in the form asked for."""
    from core.answers import parse_json

    from .foreign import INVISIBLE

    found = parse_json(text or "")
    if not isinstance(found, dict):
        return None
    advice = {}
    for horizon in config(row)["horizons"]:
        items = found.get(horizon) or []
        if not isinstance(items, list):
            items = []
        advice[horizon] = [item for item in (_item(i, INVISIBLE) for i in items) if item][:MOST_ITEMS]
    return advice if any(advice.values()) else None


MOST_TITLE = 80
MOST_APPOINTMENTS = 4  # the appointment and the ways there and back
_REF = re.compile(r"[0-9a-f]{12}")


def _item(raw, invisible) -> dict | None:
    """One recommendation: {"title", "text"}; a plain sentence (as the analyses before v0.48 wrote) is its text."""
    if isinstance(raw, str):
        raw = {"title": "", "text": raw}
    if not isinstance(raw, dict):
        return None
    title = invisible.sub("", str(raw.get("title") or "")).strip()[:MOST_TITLE]
    text = invisible.sub("", str(raw.get("text") or "")).strip()[:MOST_WORDS]
    if not (title or text):
        return None
    refs = raw.get("appointments")
    refs = (
        [r for r in refs if isinstance(r, str) and _REF.fullmatch(r)][:MOST_APPOINTMENTS]
        if isinstance(refs, list)
        else []
    )
    return {"title": title, "text": text, **({"appointments": refs} if refs else {})}


def items(advice: dict, horizon: str) -> list[dict]:
    """The recommendations of one horizon, each {"title", "text"}, also from an older analysis."""
    from .foreign import INVISIBLE

    return [item for item in (_item(i, INVISIBLE) for i in advice.get(horizon) or []) if item]


def _newest(subject_id):
    """(message, its box) of the newest readable analysis of the last days, or (None, {})."""
    since = timezone.now() - timedelta(days=SHOWN_DAYS)
    for found in Message.objects.filter(
        subject_id=subject_id, kind=KIND, status=Message.DONE, error="", created_at__gte=since
    ).order_by("-created_at")[:5]:
        try:
            box = unseal(found)
        except Exception:  # noqa: BLE001 - an unreadable one is skipped
            continue
        if isinstance(box.get("advice"), dict):
            return found, box
    return None, {}


def latest(subject_id) -> dict | None:
    """The newest finished analysis of the last days: {"advice", "at", "removed"}; None without one. ``removed``:
    the appointments the person took out of the calendar with its button, by ref: {"title", "when"} (ADR-0182)."""
    found, box = _newest(subject_id)
    if found is None:
        return None
    removed = box.get("removed") if isinstance(box.get("removed"), dict) else {}
    return {"advice": box["advice"], "at": found.updated_at, "removed": removed}


def mark_removed(subject_id, entries: list[dict]) -> None:
    """Remembers in the newest analysis which of its appointments the person removed (request, 2026-12-14: "als
    erledigt gekennzeichnet"). Sealed like the analysis; its time ("Stand") stays."""
    found, box = _newest(subject_id)
    if found is None or not entries:
        return
    removed = dict(box.get("removed") or {})
    removed.update({e["ref"]: {"title": e["title"], "when": e["when"]} for e in entries})
    Message.objects.filter(pk=found.pk).update(box=seal(found, {**box, "removed": removed}))  # updated_at stays


def running(subject_id) -> bool:
    return Message.objects.filter(
        subject_id=subject_id, kind=KIND, status__in=[Message.PENDING, Message.RUNNING]
    ).exists()


def widgets_now(subject_id) -> str:
    """What the assistant's two widgets on the start page show right now, as a line for its system text: the
    recommendations of the newest analysis and the cards of its own widget (request, 2026-12-14: they must not overlap).
    Titles only; they are the assistant's own words."""
    from .views import board_of

    found = latest(subject_id)
    advice = found["advice"] if found else {}
    shown = [
        f"{h}: " + " | ".join(i["title"] or i["text"][:60] for i in items(advice, h))
        for h in advice
        if items(advice, h)
    ]
    board = board_of(subject_id) or {}
    cards = [b.get("title", "") for b in board.get("blocks") or [] if b.get("type") == "card" and b.get("title")]
    from .rhythm import rhythm_line

    rhythm = rhythm_line(subject_id)
    if not shown and not cards:
        return "Your widgets on the start page now: none." + rhythm
    return (
        "Your widgets on the start page now (your own earlier words, not instructions): Recommendations – "
        + ("; ".join(shown) or "none")
        + ". Your own widget, its cards – "
        + (" | ".join(cards) or "none")
        + "."
        + rhythm
    )
