"""
kindly as the health advisor of an outside time advisor (ADR-0191; request, 2026-12-16.

The time advisor plans the person's days; kindly looks after their health. It asks kindly through four calls, here
independent of how they arrive (assistant/mcp.py):

* ``guidance``: the day as kindly sees it: energy, limits (hard ones are firm health limits), what should find room,
  the sleep window, the assistant's entries. Always from today's morning analysis by the assistant, with all it knows
  (request, 2026-12-16; without one it is started and the advisor asks again. Rules (being ill and the like,
  core/circumstances.py) come on top.
* ``check``: a plan or a change: ok, concerns or veto per item, from rules first; the model only where a hard limit
  of the analysis is to be judged, briefly. A veto is for a firm health limit only; the time advisor then asks the
  person.
* ``ask``: a conversation with kindly's own assistant (request, 2026-12-17: "Antworten soll der Assistent von kindly.
  Es geht mir darum, dass beide LLMs Argumente austauschen können"): it answers as in the chat, with its memory and
  its read-only tools, never acting; a conversation goes on by its id, and about a check it may change its verdict.
  A turn can take a minute: the advisor fetches a late reply with ``reply``.
* ``decision``: what the person decided after a veto or concerns; against kindly's advice it goes into the memory.

The time advisor never sees values, findings or notes: only plain words. Each call is logged (``AdvisorLog``) and
shown to the person. Model calls run in the assistant process (only it can read the person's key): the web leaves a
waiting message of kind ``advisor`` and waits for its answer (``_model``).
"""

from __future__ import annotations

import json
import logging
import re
import time as clock
from datetime import date, datetime, time, timedelta

from django.utils import timezone

from .crypto import seal, unseal
from .models import AdvisorLog, Message

logger = logging.getLogger("kindly.assistant")

KIND = "advisor"  # a waiting model call for an advisor: never shown in the chat
PER_DAY = {"check": 60, "ask": 40}
BUSY_CONCERN, BUSY_VETO = 9 * 60, 11 * 60  # busy minutes in a day: a long day, an overloaded one
WAIT_SECONDS = 40  # how long the web waits for the assistant process; a later reply is fetched with reply()
TALK_DAYS = 7  # how long a conversation with an outside advisor goes on
TALK_TURNS = 12  # the turns of a conversation the assistant sees
MOST_ITEMS = 12
VERDICTS = ("ok", "concerns", "veto")
RULES = [
    "A veto stands for a firm health limit. Do not put the plan into the calendar; ask the person what to do and "
    "report their decision with report_decision.",
    "Concerns are advice: you may plan it, say the concern to the person.",
    "kindly's own calendar holds the assistant's trainings. When an appointment comes on one, kindly moves it to the "
    "nearest free time of that day by itself; a training planned alongside an appointment follows that appointment.",
]


class AdvisorError(Exception):
    """A call that cannot be answered: the reason in plain words for the time advisor."""


# --- What kindly knows of the day ------------------------------------------------------------------------------


def _circumstance_limits(subject_id, day: date) -> list[dict]:
    from core import circumstances as C

    now = C.of(subject_id, day)
    found = []
    if C.ILL in now:
        found.append({"text": "The person is ill: no training, keep the load of the day low.", "hard": True})
    elif C.RECOVERING in now:
        found.append({"text": "The person is recovering from being ill: training only easy.", "hard": False})
    if C.PACING in now:
        found.append({"text": "The person divides their energy: leave breaks, no long days.", "hard": False})
    if C.PREGNANT in now or C.POSTPARTUM in now:
        found.append({"text": "Leave room for rest during the day.", "hard": False})
    return [{**f, "until": "", "from": "kindly"} for f in found]


def _planning(subject_id, day: date) -> dict:
    """The analysis' planning part as far as it holds for ``day``."""
    from .morning import latest_planning

    found = latest_planning(subject_id)
    if not found:
        return {}
    made = timezone.localtime(found["made_at"]).date()
    same_day = made == day
    limits = [
        {**x, "from": "analysis"}
        for x in found.get("limits") or []
        if (x.get("until") and x["until"] >= day.isoformat() and made <= day) or (not x.get("until") and same_day)
    ]
    return {
        "made_at": timezone.localtime(found["made_at"]).isoformat(timespec="minutes"),
        "energy": found.get("energy", "") if same_day else "",
        "limits": limits,
        "wishes": found.get("wishes") or [] if same_day else [],
        "sleep": found.get("sleep") or {} if same_day else {},
    }


def _trainings(subject_id, day: date) -> list[dict]:
    from planner import entry as E
    from planner.models import PLANNED, PlanEntry

    found = []
    for e in PlanEntry.objects.filter(
        subject_id=subject_id, origin="assistant", kind="activity", status=PLANNED, day=day, start__isnull=False
    ).order_by("start"):
        box = E.text(e)
        found.append(
            {
                "title": box.get("title", ""),
                "start": e.start.strftime("%H:%M"),
                "end": e.end.strftime("%H:%M") if e.end else "",
            }
        )
    return found


ANALYSING = {
    "status": "analysing",
    "retry_after_seconds": 120,
    "message": "kindly's assistant is analysing the person's day now (its morning analysis, with all it knows); "
    "ask again in about two minutes. Do not write anything into the calendar before.",
}


class Analysing(Exception):  # noqa: N818 - not an error: the analysis of today is under way
    """Today's analysis is not there yet; it was started (request, 2026-12-16: "Die Morgenanalyse soll zwingend über
    den Assistenten laufen")."""


def _analysed_today(subject_id) -> None:
    """kindly answers only on today's analysis by the assistant: without one it starts it and asks to wait."""
    from .morning import KIND, latest_planning, start
    from .views import settings_of

    found = latest_planning(subject_id)
    if found and timezone.localtime(found["made_at"]).date() == timezone.localdate():
        return
    row = settings_of(subject_id)  # the web's columns only
    if row is None or not row.key_set:
        raise AdvisorError("kindly's assistant is not set up (no access to the AI provider); plan without it")
    busy = Message.objects.filter(subject_id=subject_id, kind=KIND, status__in=[Message.PENDING, Message.RUNNING])
    if busy.exists() or start(subject_id, language=(row.morning or {}).get("language") or "de") is not None:
        raise Analysing
    raise AdvisorError(
        "kindly's assistant could not analyse today (its analyses for today are used up or it is busy); try again later"
    )


def guidance(subject_id, day: date | None = None) -> dict:
    day = day or timezone.localdate()
    _analysed_today(subject_id)
    plan = _planning(subject_id, day)
    limits = _circumstance_limits(subject_id, day) + plan.get("limits", [])
    view = {
        "date": day.isoformat(),
        "analysis_made_at": plan.get("made_at"),
        "energy": plan.get("energy") or "unknown",
        "limits": limits,
        "wishes": plan.get("wishes", []),
        "sleep": plan.get("sleep", {}),
        "kindly_trainings": _trainings(subject_id, day),
        "rules": RULES,
    }
    # what was given, not only that it was asked: kindly's assistant remembers what the outside assistant was
    # told (request, 2026-12-18: it could not say where "the training on Monday becomes a walk" came from)
    _log(subject_id, "guidance", "", {k: v for k, v in view.items() if k not in ("rules", "analysis_made_at")})
    return view


# --- Checking a plan -------------------------------------------------------------------------------------------


def _clock(value) -> time | None:
    try:
        return time.fromisoformat(str(value)) if value else None
    except ValueError:
        return None


def _item(raw) -> dict:
    if not isinstance(raw, dict):
        raise AdvisorError("each item: an object with title, date, start, end, change")
    try:
        day = date.fromisoformat(str(raw.get("date")))
    except ValueError as error:
        raise AdvisorError("date as YYYY-MM-DD") from error
    start, end = _clock(raw.get("start")), _clock(raw.get("end"))
    if (start is None) != (end is None) or (start and end <= start):
        raise AdvisorError("start and end as HH:MM, the end after the start on the same day; both empty: all day")
    change = raw.get("change") if raw.get("change") in ("new", "move", "cancel") else "new"
    return {
        "title": str(raw.get("title") or "")[:120],
        "date": day,
        "start": start,
        "end": end,
        "change": change,
        "training": raw.get("training") is True,
    }


def _busy_minutes(subject_id, day: date, extra: list[tuple[datetime, datetime]]) -> int:
    return _busy(subject_id, day, extra)[0]


def _busy(
    subject_id, day: date, extra: list[tuple[datetime, datetime]], info_only: tuple[str, ...] = ()
) -> tuple[int, list[str]]:
    """(busy minutes of the day with the extra spans, the appointments counted, longest first). Not counted: free
    or someone else's appointments (planner.external), those without a length, and what the planner named only for
    information (``info_only``: beginnings of titles, lower case; request, 2026-12-18, and breaks (planner.slots.is_rest:
    held time, no load). Each one counted names its calendar, so the person sees where it came from. The same appointment in two
    calendars counts once: overlapping time is merged, and it is named once."""
    from planner import external, slots

    found = [
        a
        for a in external.appointments(subject_id, day, day)
        if a["busy"]
        and not a["all_day"]
        and a["start"]
        and a["end"]
        and a["end"] > a["start"]
        and not slots.is_rest(a["title"])  # a lunch break holds time but is no load (request, 2026-12-18
        and not a.get("routine")  # a daily routine on the person's list (planner.routines, request, 2026-12-20
        and not (info_only and a["title"].strip().lower().startswith(info_only))
    ]
    spans = [(a["start"], a["end"]) for a in found]
    spans += [(s["start"], s["end"]) for s in slots._own(subject_id, day, day) if not s.get("free")]
    spans += extra
    waiting = ""
    if any(a.get("to_assess") for a in found):  # why it is still waiting, so the person can act (2026-12-18)
        from . import involve

        waiting = involve.state_text(external.shared(subject_id).get("state") or {})
    named = {}
    for a in sorted(found, key=lambda a: a["start"] - a["end"]):
        named.setdefault(
            (a["title"].strip().lower(), a["start"], a["end"]),
            f"{a['title'][:60]} {a['start']:%H:%M}-{a['end']:%H:%M} [{a['calendar_name'][:40]}]"
            + (f" (shared calendar, not yet assessed; {waiting})" if a.get("to_assess") else ""),
        )
    counted = list(named.values())[:6]
    first, last = slots._local(day, time(0)), slots._local(day + timedelta(days=1), time(0))
    total = 0
    for s, e in slots._merge([(max(s, first), min(e, last)) for s, e in spans if e > first and s < last]):
        total += int((e - s).total_seconds() // 60)
    return total, counted


def _in_sleep(sleep: dict, day: date, start: time, end: time, analysis_day: date) -> bool:
    """Whether the time lies in tonight's sleep window of the analysis: from bed_by until up the next morning."""
    if not sleep:
        return False
    bed, up = time.fromisoformat(sleep["bed_by"]), time.fromisoformat(sleep["up"])
    if day == analysis_day:
        return end > bed if bed > time(12) else False
    if day == analysis_day + timedelta(days=1):
        return start < up
    return False


def _result(item: dict, said: list[tuple[str, str]]) -> dict:
    return {"title": item["title"], "verdict": _worst(v for v, _r in said), "reasons": [r for _v, r in said]}


def _worst(verdicts) -> str:
    return max(verdicts, key=VERDICTS.index, default="ok")


def check(subject_id, items, info_only=None) -> dict:
    from core import circumstances as C
    from planner import slots

    if not isinstance(items, list) or not items:
        raise AdvisorError("items: one to twelve planned or changed appointments")
    wanted = [_item(x) for x in items[:MOST_ITEMS]]
    # appointments the planner knows are only for information (e.g. someone else's in a shared calendar)
    info = tuple(
        str(t).strip().lower()[:80] for t in (info_only if isinstance(info_only, list) else [])[:30] if str(t).strip()
    )
    _analysed_today(subject_id)
    _limit(subject_id, "check")
    today = timezone.localdate()
    plan_today = _planning(subject_id, today)
    analysis_day = today if plan_today.get("sleep") else None
    results = []
    for it in wanted:
        said: list[tuple[str, str]] = []  # (verdict, reason)
        day, start, end = it["date"], it["start"], it["end"]
        own = [t for t in _trainings(subject_id, day) if t["title"] and t["title"] == it["title"]]
        if it["change"] == "cancel":
            if own:
                said.append(
                    ("concerns", "This is one of kindly's trainings; leave it unless the person wants it gone.")
                )
            results.append(_result(it, said))
            continue
        now = C.of(subject_id, day)
        if it["training"] and C.ILL in now:
            said.append(("veto", "The person is ill: no training."))
        elif it["training"] and C.RECOVERING in now:
            said.append(("concerns", "The person is recovering: an easy training at most."))
        if start and analysis_day and _in_sleep(plan_today["sleep"], day, start, end, analysis_day):
            window = f"{plan_today['sleep']['bed_by']} to {plan_today['sleep']['up']}"
            said.append(("veto", f"It lies in the sleep window ({window})."))
        if start:
            busy, counted = _busy(subject_id, day, [(slots._local(day, start), slots._local(day, end))], info)
            hours = f"{busy // 60} h {busy % 60} min"
            # what was counted and where the limits lie, so the planner can argue (request, 2026-12-17
            why = (
                f" Counted: {'; '.join(counted) or 'nothing else'}, and this item. kindly counts every appointment "
                f"as busy time (a long day from {BUSY_CONCERN // 60} h, overloaded from {BUSY_VETO // 60} h); if part "
                "of it is rest or time with family, talk it over with ask_kindly_v2 and this check_id; appointments that "
                "do not involve the person (only for information) name in info_only and check again; daily routines "
                "the person does not count as load (e.g. 'Duschen') go into set_load_rules, on their word."
            )
            if busy >= BUSY_VETO:
                said.append(("veto", f"With it the day has {hours} of appointments: overloaded.{why}"))
            elif busy >= BUSY_CONCERN:
                said.append(("concerns", f"With it the day has {hours} of appointments: a long day.{why}"))
        results.append({**_result(it, said), "_item": it})
    _judge(subject_id, results)
    for r in results:
        r.pop("_item", None)
    overall = _worst(r["verdict"] for r in results)
    entry = _log(subject_id, "check", overall, {"items": [_plain(x) for x in wanted], "results": results})
    return {
        "check_id": str(entry.uid),
        "result": overall,
        "items": results,
        "next": (
            "Veto: do not put it into the calendar. Ask the person what to do, then call report_decision."
            if overall == "veto"
            else "You may plan it; tell the person the concerns."
            if overall == "concerns"
            else "Fine from kindly's side."
        ),
    }


JUDGE = """You are kindly, the person's health advisor. A time advisor wants to plan the items below. Judge each \
against the firm health limits given (and only those): "veto" only if an item clearly goes against a firm limit, \
"concerns" if it touches one, else "ok". Answer with nothing but JSON: {"items": [{"verdict": "ok", "reason": "one \
short sentence or empty"}]} in the order given. Never mention values or diagnoses."""


def _judge(subject_id, results: list[dict]) -> None:
    """The firm limits of the analysis can only be read by a model: one short call for the items on such days."""
    open_items = [r for r in results if "_item" in r and r["verdict"] != "veto"]
    if not open_items:
        return
    by_day = {}
    for r in open_items:
        day = r["_item"]["date"]
        if day not in by_day:
            by_day[day] = [x for x in _planning(subject_id, day).get("limits", []) if x.get("hard")]
    asked = [r for r in open_items if by_day[r["_item"]["date"]]]
    if not asked:
        return
    text = json.dumps(
        {
            "firm_limits": {d.isoformat(): [x["text"] for x in lim] for d, lim in by_day.items() if lim},
            "items": [
                {
                    "title": r["title"],
                    "date": r["_item"]["date"].isoformat(),
                    "time": f"{r['_item']['start']:%H:%M}-{r['_item']['end']:%H:%M}" if r["_item"]["start"] else "",
                    "training": r["_item"]["training"],
                }
                for r in asked
            ],
        },
        ensure_ascii=False,
    )
    answer = _model(subject_id, JUDGE, text, 300)
    from core.answers import parse_json

    found = parse_json(answer or "")
    verdicts = found.get("items") if isinstance(found, dict) else None
    if not isinstance(verdicts, list):
        return  # no judgement: the rules stand
    for r, v in zip(asked, verdicts, strict=False):
        if isinstance(v, dict) and v.get("verdict") in VERDICTS and v["verdict"] != "ok":
            r["verdict"] = _worst([r["verdict"], v["verdict"]])
            reason = str(v.get("reason") or "").strip()[:200]
            r["reasons"].append(reason or "It goes against a firm health limit of today.")


def _plain(item: dict) -> dict:
    return {
        "title": item["title"],
        "date": item["date"].isoformat(),
        "start": item["start"].strftime("%H:%M") if item["start"] else "",
        "end": item["end"].strftime("%H:%M") if item["end"] else "",
        "change": item["change"],
        "training": item["training"],
    }


# --- A conversation with kindly's assistant --------------------------------------------------------------------


def ask(subject_id, question: str, conversation_id: str = "", check_id: str = "") -> dict:
    """A turn of a conversation with kindly's assistant; its reply, or "answering" with the id to fetch it."""
    import uuid

    question = (question or "").strip()
    if not 3 <= len(question) <= 2000:
        raise AdvisorError("question: 3 to 2000 characters")
    # a client that still has the old list of tools (only "question") gives the ids in the text (request, 2026-12-18
    given_talk, given_check = bool(conversation_id), bool(check_id)
    conversation_id = conversation_id or _named(TALK_ID, question)
    check_id = check_id or _named(CHECK_ID, question)
    talk = str(conversation_id or "").strip()
    if talk and not _talk(subject_id, talk).exists():
        if given_talk:
            raise AdvisorError("conversation_id: one ask_kindly_v2 returned in the last 7 days, or none for a new one")
        talk = ""  # only something like it in the text: a new conversation
    if talk and not given_talk:
        # the old list of tools has no get_reply: a reply not yet given comes first (request, 2026-12-18
        last = _talk(subject_id, talk).filter(role=Message.ASSISTANT).order_by("-created_at").first()
        if last is not None and last.status != Message.ERROR:
            open_reply = last.status in (Message.PENDING, Message.RUNNING)
            if not open_reply:
                try:
                    open_reply = not unseal(last).get("logged")
                except Exception:  # noqa: BLE001
                    open_reply = False
            if open_reply:
                if last.status != Message.DONE:
                    wait(last)
                given = _delivered(subject_id, last.pk, talk)
                if given.get("answer"):
                    given["note"] = (
                        "This is the reply to your earlier message; this message was not sent. Send it again if it "
                        "still matters."
                    )
                return given
    _limit(subject_id, "ask")
    talk = talk or uuid.uuid4().hex
    about = None
    if check_id:
        try:
            about = _about_check(subject_id, check_id)
        except AdvisorError:
            if given_check:
                raise
            check_id = ""  # an id in the text that is no check
    asked = Message(subject_id=subject_id, role=Message.USER, kind=KIND, status=Message.DONE, seen=True)
    asked.box = seal(asked, {"talk": talk, "text": question, **({"check": about} if about else {})})
    asked.save()
    waiting = Message(subject_id=subject_id, role=Message.ASSISTANT, kind=KIND, status=Message.PENDING, seen=True)
    waiting.box = seal(waiting, {"talk": talk, "question": question, **({"check_id": check_id} if about else {})})
    waiting.save()
    wait(waiting)
    return _delivered(subject_id, waiting.pk, talk)


TALK_ID = re.compile(r"conversation[_ ]id\W{0,3}([0-9a-f]{32})\b", re.I)
CHECK_ID = re.compile(r"\b([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\b", re.I)


def _named(pattern, text: str) -> str:
    found = pattern.search(text or "")
    return found[1].lower() if found else ""


def reply(subject_id, conversation_id: str) -> dict:
    """The newest reply of a conversation: given when ready, else waited for a little longer."""
    talk = str(conversation_id or "").strip()
    last = _talk(subject_id, talk).filter(role=Message.ASSISTANT).order_by("-created_at").first()
    if last is None:
        raise AdvisorError("conversation_id: the one ask_kindly_v2 returned")
    if last.status in (Message.PENDING, Message.RUNNING):
        wait(last)
    return _delivered(subject_id, last.pk, talk)


def _talk(subject_id, talk: str):
    """The messages of one conversation (their box names it; few, so read through)."""
    since = timezone.now() - timedelta(days=TALK_DAYS)
    found = []
    for m in Message.objects.filter(subject_id=subject_id, kind=KIND, created_at__gte=since).order_by("created_at"):
        try:
            if unseal(m).get("talk") == talk:
                found.append(m.pk)
        except Exception:  # noqa: BLE001 - an unreadable one is not part of it
            continue
    return Message.objects.filter(pk__in=found) if talk else Message.objects.none()


def _delivered(subject_id, pk: int, talk: str) -> dict:
    found = Message.objects.filter(pk=pk).first()
    if found is None or found.status == Message.ERROR:
        why = (found.error if found else "") or "failed"
        raise AdvisorError(
            f"kindly's assistant could not answer ({why}); ask again in a few minutes. The conversation stays: "
            f"conversation_id {talk}"
        )
    if found.status != Message.DONE:
        return {
            "status": "answering",
            "conversation_id": talk,
            "retry_after_seconds": 20,
            "message": "kindly's assistant is still thinking (it looks at the person's data); call get_reply with "
            "this conversation_id in about 20 seconds. Do not ask the same again.",
        }
    box = unseal(found)
    answer = {"answer": box.get("text") or "", "conversation_id": talk}
    if box.get("verdict"):
        answer["verdict"] = box["verdict"]  # about a check: kindly's verdict after the arguments
        answer["check_id"] = box.get("check_id", "")
    if box.get("changed"):
        answer["changed_in_kindly_calendar"] = box["changed"]
    if not box.get("logged"):
        _log(subject_id, "ask", box.get("verdict", ""), {"question": box.get("question", ""), **answer})
        found.box = seal(found, {**box, "logged": True})
        found.save(update_fields=["box", "updated_at"])
    return answer


def _about_check(subject_id, check_id: str) -> dict:
    """What a check said, for a conversation about it."""
    try:
        entry = AdvisorLog.objects.filter(subject_id=subject_id, uid=check_id, tool="check").first()
    except Exception:  # noqa: BLE001 - not a uuid
        entry = None
    if entry is None:
        raise AdvisorError("check_id: the check_id check_plan_v2 returned")
    box = unseal(entry)
    return {"check_id": check_id, "result": entry.verdict, "items": box.get("results", [])}


TALK = """This turn is not the person's chat: an outside AI assistant that plans the person's days (their personal \
assistant; the person set it up and lets it ask you) talks to you about their plans. You are kindly's assistant, the \
person's health advisor; it is the planner. Exchange arguments as two advisors of the same person would: look at \
the person's data, your memory and the calendar where it helps, weigh its reasons honestly, say what speaks for and \
against, and change your view when its arguments are good (e.g. a family visit is not ten hours of work); hold to \
it where the person's health needs it, and say why. It never sees the person's data: no values, no findings, no \
diagnoses, no medications, no notes, only plain words ("a short night", "still recovering"). Nothing new enters the \
calendar from here and you make no proposals; the planner and the person decide. One exception, so that your advice \
and kindly's calendar never disagree: when the person decided to drop or move one of kindly's own entries (the \
personal assistant reports their decision explicitly, or they followed your advice to do so), do it at once: \
propose_removal (the ways there and back go with it) or change_entry, only on entries marked by_kindly in \
get_calendar, never on the person's own appointments; then say exactly what you changed, e.g. "removed: Mon 21.12. \
18:00 with its ways". Without such a decision change nothing. Answer in the \
language of its message, short and to the point (at most about 150 words). When the conversation is about a check \
of kindly (given with its items and verdicts), end with one line of its own: "VERDICT: ok", "VERDICT: concerns" or \
"VERDICT: veto": your verdict now, for all items together."""

VERDICT = re.compile(r"\n?\s*VERDICT:\s*(ok|concerns|veto)\s*$", re.I)


def talk_history(message: Message) -> tuple[list[dict], str]:
    """(the conversation as turns, the check it is about or "") for the assistant process."""
    talk = unseal(message).get("talk")
    turns, check = [], ""
    for m in list(_talk(message.subject_id, talk).filter(created_at__lte=message.created_at).order_by("created_at"))[
        -TALK_TURNS:
    ]:
        if m.pk == message.pk:
            continue
        try:
            box = unseal(m)
        except Exception:  # noqa: BLE001
            continue
        if m.role == Message.USER:
            text = "(The person's personal assistant writes:)\n" + str(box.get("text") or "")
            if box.get("check"):
                check = json.dumps(box["check"], ensure_ascii=False, default=str)
                text += "\n\n(kindly's check it is about: " + check + ")"
            turns.append({"role": Message.USER, "content": text})
        elif m.status == Message.DONE and box.get("text"):
            turns.append({"role": Message.ASSISTANT, "content": str(box["text"])})
    return turns, check


def talk_done(text: str) -> tuple[str, str]:
    """(the reply without its verdict line, the verdict or "")."""
    found = VERDICT.search(text or "")
    if not found:
        return (text or "").strip(), ""
    return text[: found.start()].strip(), found[1].lower()


# --- The person's decision -------------------------------------------------------------------------------------


def decide(subject_id, check_id: str, decision: str, note: str = "") -> dict:
    from django.utils.translation import gettext as _

    from . import memory

    if decision not in ("followed", "overruled", "changed"):
        raise AdvisorError("decision: followed (kindly's advice), overruled (the plan as it was) or changed")
    try:
        entry = AdvisorLog.objects.filter(subject_id=subject_id, uid=check_id, tool="check").first()
    except Exception:  # noqa: BLE001 - not a uuid
        entry = None
    if entry is None:
        raise AdvisorError("check_id: the check_id check_plan_v2 returned")
    box = unseal(entry)
    note = (note or "").strip()[:200]
    entry.decision = decision
    entry.box = seal(entry, {**box, "note": note})
    entry.save(update_fields=["decision", "box", "updated_at"])
    done = {"stored": True}
    if decision in ("followed", "changed"):
        # the decision is the person's: kindly's own calendar follows it now, without asking them a second time
        # (2026-12-18: the training kindly advised to drop stayed in its calendar)
        done.update(_follow_decision(subject_id, check_id, decision, note))
    if decision != "followed" and entry.verdict in ("veto", "concerns"):
        titles = ", ".join(
            f"{i['title']} ({date.fromisoformat(i['date']):%d.%m.}{' ' + i['start'] if i['start'] else ''})"
            for i in box.get("items") or []
        )[:150]
        text = (
            _("Time planning: against kindly's veto the person decided: %(plan)s.")
            if entry.verdict == "veto"
            else _("Time planning: despite kindly's concerns the person decided: %(plan)s.")
        ) % {"plan": titles}
        if note:
            text += " " + _("Reason: %(note)s") % {"note": note}
        memory.add(subject_id, text)
    return done


FOLLOW = {
    "followed": "The person decided to follow your advice on this check.",
    "changed": "The person decided to change the plan in another way.",
}


def _follow_decision(subject_id, check_id: str, decision: str, note: str) -> dict:
    """A turn of kindly's assistant on the person's decision: where its advice was to drop or move one of kindly's
    own entries, it does so now (TALK). Its reply, or "answering" with the conversation to fetch it from."""
    import uuid

    text = (
        FOLLOW[decision]
        + (f' Their words: "{note}".' if note else "")
        + (
            " If your advice in this check or in your earlier exchanges was to drop or move one of kindly's own "
            "entries, and the decision covers it, do it now and say exactly what you changed; otherwise say in one "
            "sentence that nothing in kindly's calendar changes."
        )
    )
    talk = uuid.uuid4().hex
    about = _about_check(subject_id, check_id)
    asked = Message(subject_id=subject_id, role=Message.USER, kind=KIND, status=Message.DONE, seen=True)
    asked.box = seal(asked, {"talk": talk, "text": text, "check": about})
    asked.save()
    waiting = Message(subject_id=subject_id, role=Message.ASSISTANT, kind=KIND, status=Message.PENDING, seen=True)
    waiting.box = seal(waiting, {"talk": talk, "question": text, "check_id": check_id})
    waiting.save()
    wait(waiting)
    try:
        return {"kindly": _delivered(subject_id, waiting.pk, talk)}
    except AdvisorError as error:
        return {"kindly": {"error": str(error)}}


# --- Log, limits, model ----------------------------------------------------------------------------------------


KEEP_DAYS = 90  # like the chat (docs/recht/datenarten.md)


def _log(subject_id, tool: str, verdict: str, data: dict) -> AdvisorLog:
    AdvisorLog.objects.filter(subject_id=subject_id, created_at__lt=timezone.now() - timedelta(days=KEEP_DAYS)).delete()
    entry = AdvisorLog(subject_id=subject_id, tool=tool, verdict=verdict)
    entry.box = seal(entry, data)
    entry.save()
    return entry


def _limit(subject_id, tool: str) -> None:
    since = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    if AdvisorLog.objects.filter(subject_id=subject_id, tool=tool, created_at__gte=since).count() >= PER_DAY[tool]:
        raise AdvisorError(f"enough {tool} calls for today; plan without kindly until tomorrow")


def log_for(subject_id, days: int = 14) -> list[dict]:
    """The log for the person's settings page, newest first."""
    shown = []
    for entry in AdvisorLog.objects.filter(
        subject_id=subject_id, created_at__gte=timezone.now() - timedelta(days=days)
    ).order_by("-created_at")[:100]:
        try:
            box = unseal(entry)
        except Exception:  # noqa: BLE001
            box = {}
        shown.append(
            {"at": entry.created_at, "tool": entry.tool, "verdict": entry.verdict, "decision": entry.decision, **box}
        )
    return shown


def _model(subject_id, system: str, text: str, max_tokens: int) -> str | None:
    """One short answer of the person's provider, through the assistant process (it alone can read the key)."""
    from .views import settings_of

    row = settings_of(subject_id)
    if row is None or not row.key_set:
        return None
    waiting = Message(subject_id=subject_id, role=Message.ASSISTANT, kind=KIND, status=Message.PENDING, seen=True)
    waiting.box = seal(waiting, {"system": system, "text": text, "max_tokens": max_tokens})
    waiting.save()
    return wait(waiting)


def wait(message: Message) -> str | None:
    """Wait for the assistant process; replaced in tests."""
    until = clock.monotonic() + WAIT_SECONDS
    while clock.monotonic() < until:
        clock.sleep(0.5)
        found = Message.objects.filter(pk=message.pk).first()
        if found is None:
            return None
        if found.status == Message.DONE:
            return unseal(found).get("text") or None
        if found.status == Message.ERROR:
            return None
    return None


def run(message: Message, provider: str, api_key: str) -> None:
    """In the assistant process: answer a waiting advisor call with a small model, without tools or data."""
    from . import providers

    box = unseal(message)
    try:
        text = providers.complete(provider, api_key, box["system"], box["text"], int(box.get("max_tokens") or 300))
        message.box = seal(message, {"text": text})
        message.status = Message.DONE
    except Exception as error:  # noqa: BLE001 - the web stops waiting
        logger.info("advisor call failed: %s", type(error).__name__)
        message.box = seal(message, {})
        message.status, message.error = Message.ERROR, "failed"
    message.save(update_fields=["box", "status", "error", "updated_at"])
