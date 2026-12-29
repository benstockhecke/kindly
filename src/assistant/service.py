"""
The assistant process (ADR-0083): takes waiting answers, asks the person's
provider with their key and the allowed data, and writes the answer into
the message while it comes (the chat polls it). Runs in its own container
(``run_assistant``) with the worker's database role and keys, so chats do
not wait behind imports.
"""

from __future__ import annotations

import logging
import time
from datetime import timedelta

from django.utils import timezone, translation
from django.utils.translation import gettext as _

from core.rls import subject_context

from . import images, providers
from .crypto import seal, unseal
from .models import CONSENT_VERSION, AssistantSettings, Message
from .morning import task as morning_task
from .morning import widgets_now as morning_widgets
from .rhythm import task as board_task

LIFESTYLE_AREAS = frozenset({"activity", "sleep", "training", "nutrition", "body", "habits", "weather"})

logger = logging.getLogger("kindly.assistant")

HISTORY = 30  # earlier messages sent along
SAVE_EVERY = 0.4  # seconds between writing the growing answer
NOTHING = "NOTHING"
RETENTION_DAYS = 90


def key_ref(settings_row: AssistantSettings) -> int:
    """The binding of the encrypted key: negative, so it never equals a source connection's id."""
    return -settings_row.pk


def store_key(settings_row: AssistantSettings, api_key: str) -> None:
    from sources import crypto

    kid, ciphertext = crypto.encrypt(
        {"api_key": api_key.strip()}, subject_id=settings_row.subject_id, connection_id=key_ref(settings_row)
    )
    settings_row.key_id, settings_row.ciphertext = kid, ciphertext
    tail = api_key.strip()[-4:]
    settings_row.key_hint, settings_row.key_status, settings_row.key_set = tail, "", True


def _api_key(settings_row: AssistantSettings) -> str:
    from sources import crypto

    return crypto.decrypt(
        bytes(settings_row.ciphertext),
        kid=settings_row.key_id,
        subject_id=settings_row.subject_id,
        connection_id=key_ref(settings_row),
    )["api_key"]


def _history(message: Message) -> tuple[list[dict], str]:
    """(the messages that go word for word, the summary of what lies before them): once there is a summary
    (assistant/digest.py, ADR-0183) only what came after it goes word for word."""
    from . import digest

    recap = digest.recap(message.subject_id)
    earlier = (
        Message.objects.filter(
            subject_id=message.subject_id,
            created_at__lt=message.created_at,
            role__in=[Message.USER, Message.ASSISTANT],
            status=Message.DONE,
        )
        .exclude(kind__in=["nudge", "morning", "board", "advisor", "board_check"])
        .order_by("-created_at")
    )
    if recap:
        earlier = earlier.filter(created_at__gt=timezone.datetime.fromisoformat(recap["upto"]))
    earlier = list(earlier[:HISTORY])
    found = []
    for n, item in enumerate(reversed(earlier)):
        try:
            box = unseal(item)
        except Exception:  # noqa: BLE001 - an unreadable message is left out
            continue
        text = box.get("text", "")
        pictures = images.of_message(box)
        if text and box.get("proposal"):  # what became of its proposal (request, 2026-12-16
            text += f"\n\n[kindly: {outcome(box)}]"
        if box.get("actions"):  # what it did in the calendar itself (request, 2026-12-17
            text += "\n\n[kindly: you did in the calendar: " + "; ".join(box["actions"]) + "]"
        if box.get("stopped"):
            text += "\n\n[kindly: the person stopped this answer here]"
        if pictures and len(earlier) - n > images.SHOWN:  # only the newest pictures go along
            text = (text + "\n\n" if text else "") + f"[{len(pictures)} photo(s), no longer shown]"
            pictures = []
        if pictures and not text:
            text = "(photo)"
        if text:
            found.append({"role": item.role, "content": text, **({"images": pictures} if pictures else {})})
    while found and found[0]["role"] != Message.USER:  # the conversation must begin with the person
        found.pop(0)
    return found, recap.get("text", "")


WAIT_FOR_ACTION = timedelta(seconds=90)  # an answer after a confirmation waits this long for the worker


def _label(proposal: dict) -> str:
    return str(proposal.get("label") or proposal.get("title") or proposal.get("name") or "")[:160]


def outcome(box: dict) -> str:
    """For the model: whether the person confirmed or cancelled the proposal of an answer, and how it went. Error
    details of a source never hold its own words (sources/errors.py)."""
    from sources.models import SourceAction

    what = f"your proposal '{_label(box['proposal'])}'"
    if box.get("proposal_declined"):
        return f"the person cancelled {what}; nothing was done"
    if not box.get("proposal_done"):
        return f"the person has not confirmed {what} (yet); nothing was done"
    action = SourceAction.objects.filter(pk=box.get("proposal_action")).first() if box.get("proposal_action") else None
    if action is None:
        return f"the person confirmed {what} and it was done"
    if action.status == SourceAction.Status.DONE:
        return f"the person confirmed {what} and it was carried out successfully"
    if action.status == SourceAction.Status.FAILED:
        result = action.result or {}
        why = "; ".join(str(result[k])[:120] for k in ("error", "detail") if result.get(k)) or "unknown"
        return f"the person confirmed {what}, but carrying it out failed ({why}); nothing was changed there"
    return f"the person confirmed {what}; kindly is still carrying it out in the background"


def _waits(pk: int, subject_id) -> bool:
    """An answer after a confirmation waits until the worker has carried out what was confirmed (at most 90 s)."""
    from sources.models import SourceAction

    with subject_context(subject_id):
        message = Message.objects.filter(pk=pk).first()
        if message is None or message.created_at < timezone.now() - WAIT_FOR_ACTION:
            return False
        try:
            if not unseal(message).get("after_confirm"):
                return False
        except Exception:  # noqa: BLE001 - answer() deals with an unreadable message
            return False
        earlier = (
            Message.objects.filter(subject_id=subject_id, role=Message.ASSISTANT, created_at__lt=message.created_at)
            .exclude(kind__in=["nudge", "morning", "board", "board_check"])
            .order_by("-created_at")
        )
        for item in earlier[:5]:
            try:
                box = unseal(item)
            except Exception:  # noqa: BLE001
                continue
            if box.get("proposal_action"):
                return SourceAction.objects.filter(
                    pk=box["proposal_action"], status=SourceAction.Status.PENDING
                ).exists()
            if box.get("proposal"):
                return False
    return False


def process_pending(limit: int = 3) -> int:
    done = 0
    waiting = list(
        Message.objects.filter(role=Message.ASSISTANT, status=Message.PENDING)
        .exclude(kind="advisor")  # in a lane of their own (process_advisor)
        .order_by("created_at")
        .values_list("pk", "subject_id")[: limit * 4]
    )
    for pk, subject_id in waiting:
        if done >= limit:
            break
        if _waits(pk, subject_id):
            continue
        done += answer(pk, subject_id)
    return done


def _exchange(message: Message, talk: bool, nudge: bool) -> str:
    """What it knows of its other conversation about the person's plans (assistant/exchange.py)."""
    from . import exchange

    try:
        return exchange.for_talk(message) if talk else ("" if nudge else exchange.for_chat(message.subject_id))
    except Exception as error:  # noqa: BLE001 - an answer never fails for it
        logger.warning("exchange not read: %s", type(error).__name__)
        return ""


def _talk_task() -> str:
    from .advisor import TALK

    return TALK


def process_advisor(limit: int = 5) -> int:
    """The short questions of an outside advisor, in a lane of their own: they never wait behind a chat answer or a
    morning analysis, which can take minutes (request, 2026-12-17: ask_kindly gave up after 45 s, every time)."""
    waiting = list(
        Message.objects.filter(role=Message.ASSISTANT, status=Message.PENDING, kind="advisor")
        .order_by("created_at")
        .values_list("pk", "subject_id")[:limit]
    )
    return sum(answer(pk, subject_id) for pk, subject_id in waiting)


def answer(pk: int, subject_id) -> int:
    with subject_context(subject_id):
        message = Message.objects.filter(pk=pk, status=Message.PENDING).first()
        if message is None:
            return 0
        message.status = Message.RUNNING
        message.save(update_fields=["status", "updated_at"])
        meta = unseal(message)
        settings_row = AssistantSettings.objects.filter(subject_id=subject_id).first()
        if settings_row is None or not settings_row.key_set or not settings_row.ciphertext:
            return _fail(message, meta, "no_key")
        from .data import Tools
        from .prompt import system

        nudge = message.kind == "nudge"
        morning = message.kind == "morning"  # the morning analysis (ADR-0172, assistant/morning.py)
        check = message.kind == "board_check"  # a look at its widget during the day (assistant/rhythm.py)
        # a turn of a conversation with the person's outside assistant (ADR-0191; request, 2026-12-17
        talk = message.kind == "advisor" and bool(meta.get("talk"))
        quiet = nudge or morning or check or talk  # nobody waits in the chat for it
        if settings_row.consent_version != CONSENT_VERSION:  # nothing leaves without the consent (ADR-0103)
            return _fail(message, meta, "no_consent")
        try:
            api_key = _api_key(settings_row)
        except Exception:  # noqa: BLE001 - an unreadable key: never leave the message running
            return _fail(message, meta, "failed")
        if message.kind == "advisor" and not talk:  # a short call for the time advisor (ADR-0191): no tools, no data
            from . import advisor

            advisor.run(message, settings_row.provider, api_key)
            return 1

        def researcher(questions):  # separate call: the question only, no data (ADR-0085)
            return providers.research(settings_row.provider, api_key, settings_row.model, questions)

        def question_check(questions):  # a second look before a question leaves kindly (ADR-0088)
            import json

            from .data import QUESTION_CHECK

            found = providers.parse_json(
                providers.complete(
                    settings_row.provider, api_key, QUESTION_CHECK, json.dumps(questions, ensure_ascii=False), 200
                )
            )
            return found.get("general") if isinstance(found, dict) and isinstance(found.get("general"), list) else []

        # the daily remark only about everyday values, never vitals, CPAP or mood (R-04, ADR-0106). The morning
        # analysis is the assistant itself with everything it has in the chat, as if the person asked for the
        # analysis there (ADR-0185; request, 2026-12-14: "den Assistenten als Entität behandeln, die die Analyse
        # übernimmt")
        areas = settings_row.areas
        if nudge:
            areas = [a for a in settings_row.areas if a in LIFESTYLE_AREAS]
        tools = Tools(
            subject_id,
            areas,
            message,
            researcher=None if nudge or talk else researcher,
            question_check=question_check,
            read_only=talk,  # in a conversation with the outside assistant it acts on nothing
        )
        history, recap = ([], "") if nudge or talk else _history(message)
        if talk:
            from . import advisor

            history, _about = advisor.talk_history(message)
        if nudge:
            history = [{"role": Message.USER, "content": "(kindly opened the start page)"}]
        if morning:
            asked = "(The person asks you for the morning analysis now, as described in the system text.)"
            if history and history[-1]["role"] == Message.USER:  # a question left open in the chat: one turn
                history[-1] = {**history[-1], "content": history[-1]["content"] + "\n\n" + asked}
            else:
                history.append({"role": Message.USER, "content": asked})
        if check:
            from .rhythm import ASKED

            if history and history[-1]["role"] == Message.USER:
                history[-1] = {**history[-1], "content": history[-1]["content"] + "\n\n" + ASKED}
            else:
                history.append({"role": Message.USER, "content": ASKED})
        if not history:
            return _fail(message, meta, "failed")
        # what the person wrote themselves may appear in a research question (AST-03)
        tools.own_text = next((m["content"] for m in reversed(history) if m["role"] == Message.USER), "")
        from . import abilities, overview

        language = meta.get("language", "de")
        from . import digest

        profile, remembered = digest.memory_for_prompt(subject_id)
        parts = system(
            # a chat knows itself and kindly (ADR-0181); kindly's own short turns (remark, morning) do not need it
            about="" if nudge else abilities.general(language),
            uses="" if nudge else abilities.of_person(subject_id, settings_row, tools.areas, language),
            overview=overview.for_prompt(subject_id, tools.domains),  # by the areas of this turn (ADR-0180)
            instructions=instructions_of(settings_row),
            page=meta.get("page"),
            memory=remembered,
            profile=profile,
            recap=recap,
            widgets="" if nudge or talk else morning_widgets(subject_id),
            exchange=_exchange(message, talk, nudge),
            areas=tools.areas,  # what this turn really reads (the remark: fewer)
            subject_id=subject_id,
            language=meta.get("language", "de"),
            nudge=nudge,
            task=morning_task(settings_row)
            if morning
            else (board_task(subject_id) if check else (_talk_task() if talk else "")),
        )
        last, written, looked = [0.0], [""], [0.0]

        def stop_asked() -> None:
            """The person pressed stop (views.stop): the answer ends where it is (request, 2026-12-17."""
            if quiet or time.monotonic() - looked[0] < STOP_LOOK:
                return
            looked[0] = time.monotonic()
            if Message.objects.filter(pk=message.pk, error=STOP).exists():
                raise providers.Stopped

        def on_text(text: str) -> None:
            written[0] = text
            stop_asked()
            if quiet or time.monotonic() - last[0] < SAVE_EVERY:
                return
            last[0] = time.monotonic()
            message.box = seal(message, {**meta, "text": text})
            message.save(update_fields=["box", "updated_at"])

        tools.before_each = stop_asked

        try:
            result = providers.run(
                settings_row.provider, api_key, settings_row.model, parts, history, tools, on_text, settings_row.effort
            )
        except providers.Stopped:  # what it wrote so far stays, and what it did (request, 2026-12-17
            message.box = seal(
                message,
                {
                    **meta,
                    "text": written[0].strip(),
                    "stopped": True,
                    "sources": tools.sources,
                    "sent": sorted(set(tools.sent)),
                    "charts": tools.charts,
                    "actions": tools.actions,
                },
            )
            message.status, message.error = Message.DONE, STOPPED
            message.save(update_fields=["box", "status", "error", "updated_at"])
            put_board(subject_id, tools)
            return 1
        except providers.ProviderError as error:
            if error.code == "key_rejected":
                settings_row.key_status = "rejected"
                settings_row.save(update_fields=["key_status", "updated_at"])
            logger.info("assistant answer failed: %s", error.code)
            return _fail(message, meta, error.code)
        except Exception as error:  # noqa: BLE001 - never leave a message running
            logger.warning("assistant answer failed: %s", type(error).__name__)
            return _fail(message, meta, "failed")
        text = result.text.strip()
        if talk:
            from . import advisor

            said, verdict = advisor.talk_done(text)
            message.box = seal(
                message,
                {
                    **meta,
                    "text": said,
                    **({"verdict": verdict} if verdict else {}),
                    # what it changed in kindly's own calendar on the person's decision: told to both
                    **({"changed": list(tools.actions)} if tools.actions else {}),
                },
            )
            tell_actions(subject_id, tools, meta.get("language", "de"))
            message.status, message.error = Message.DONE, ("" if said else "empty")
            if not said:
                message.status = Message.ERROR
            message.save(update_fields=["box", "status", "error", "updated_at"])
            return 1
        if morning:
            return _morning_done(message, meta, settings_row, api_key, tools, text)
        if check:  # nothing for the chat: only the widget
            message.box = seal(message, {**meta, "text": ""})
            message.status, message.error, message.seen = Message.DONE, "", True
            message.save(update_fields=["box", "status", "error", "seen", "updated_at"])
            put_board(subject_id, tools)
            tell_actions(subject_id, tools, meta.get("language", "de"))
            return 1
        if nudge and (not text or text.strip(" .").upper() == NOTHING):
            # kept, but never shown: it marks the day's try, so the start page does not ask again
            message.box = seal(message, {**meta, "text": ""})
            message.status, message.error, message.seen = Message.DONE, "nothing", True
            message.save(update_fields=["box", "status", "error", "seen", "updated_at"])
            put_board(subject_id, tools)  # nothing to say in the chat, but perhaps on its widget
            return 1
        if settings_row.key_status != "ok":
            settings_row.key_status = "ok"
            settings_row.save(update_fields=["key_status", "updated_at"])
        if not text:  # the rounds ran out without an answer (AST-09): say so instead of "…"
            with translation.override(meta.get("language", "de")):
                text = str(_("I did not come to a result this time. Please ask again, perhaps a little more narrowly."))
        message.box = seal(
            message,
            {
                **meta,
                "text": text,
                "sources": tools.sources,
                "sent": sorted(set(tools.sent)),
                "proposal": tools.proposal,
                "ask": tools.ask,
                "charts": tools.charts,
                "actions": tools.actions,
            },
        )
        message.status, message.seen = Message.DONE, not nudge
        message.save(update_fields=["box", "status", "seen", "updated_at"])
        put_board(subject_id, tools)
        # After the answer: memory and shared knowledge, each through its own check (ADR-0087).
        learn(
            settings_row.provider,
            api_key,
            subject_id,
            tools,
            [] if nudge else [m["content"] for m in history if m["role"] == Message.USER][-4:],
        )
        if not quiet:  # after an answer of the chat: what has grown old is condensed (ADR-0183)
            digest.after_turn(settings_row.provider, api_key, subject_id)
    return 1


def _morning_done(message: Message, meta: dict, settings_row, api_key: str, tools, text: str) -> int:
    from .morning import parse

    advice = parse(text, settings_row)
    if advice is None:  # not in the form asked for: the last analysis stays shown
        return _fail(message, meta, "unreadable")
    from .morning import planning

    message.box = seal(
        message,
        {
            **meta,
            "advice": advice,
            "planning": planning(text),  # for the time advisor (ADR-0191)
            "sources": tools.sources,
            "sent": sorted(set(tools.sent)),
        },
    )
    message.status, message.error, message.seen = Message.DONE, "", True
    message.save(update_fields=["box", "status", "error", "seen", "updated_at"])
    put_board(message.subject_id, tools)
    tell_actions(message.subject_id, tools, meta.get("language", "de"))
    if settings_row.key_status != "ok":
        settings_row.key_status = "ok"
        settings_row.save(update_fields=["key_status", "updated_at"])
    learn(settings_row.provider, api_key, message.subject_id, tools, [])
    return 1


BOARD = "board"
STOP, STOPPED = "stop", "stopped"  # asked by the person (views.stop); then ended there
STOP_LOOK = 1.0  # seconds between looks whether the person pressed stop


def tell_actions(subject_id, tools, language: str) -> None:
    """What the assistant changed in the calendar in a turn nobody watches (the morning analysis, a look at its
    widget): a message in the chat, so the person sees it (request, 2026-12-17."""
    if not tools.actions:
        return
    with translation.override(language):
        text = str(_("I changed your calendar:")) + "\n" + "\n".join(f"- {a}" for a in tools.actions)
    note = Message(subject_id=subject_id, role=Message.ASSISTANT, kind="calendar", status=Message.DONE, seen=False)
    note.box = seal(note, {"text": text})
    note.save()


def put_board(subject_id, tools) -> None:
    """What the assistant put on its widget (ADR-0176, ``set_board``): a message of its own that never shows in the
    chat; the newest is shown."""
    if not tools.board:
        if getattr(tools, "board_kept", False):  # checked, and it still fits (request, 2026-12-17
            from .rhythm import checked

            checked(subject_id)
        return
    board = Message(subject_id=subject_id, role=Message.ASSISTANT, kind=BOARD, status=Message.DONE, seen=True)
    board.box = seal(board, {"board": tools.board})
    board.save()


def learn(provider: str, api_key: str, subject_id, tools, own_words: list[str]) -> None:
    from . import knowledge, learning

    steps = (
        ("memory writer", lambda: learning.from_person(provider, api_key, subject_id, own_words + tools.notes_read)),
        ("insights", lambda: [learning.insight(provider, api_key, tools, i) for i in tools.insights]),
        ("knowledge", lambda: knowledge.check_all(provider, api_key, tools.findings, subject_id)),
    )
    for name, step in steps:
        try:
            step()
        except Exception as error:  # noqa: BLE001 - learning never breaks the chat
            logger.warning("assistant %s failed: %s", name, type(error).__name__)


def _fail(message: Message, meta: dict, code: str) -> int:
    if message.kind == "nudge":  # a remark that failed is not shown, and not tried again today
        message.status, message.error, message.seen = Message.DONE, "nothing", True
        message.save(update_fields=["status", "error", "seen", "updated_at"])
        return 1
    if message.kind == "board_check":  # never in the chat; the next one tries again
        message.status, message.error, message.seen = Message.DONE, code[:40], True
        message.save(update_fields=["status", "error", "seen", "updated_at"])
        return 1
    if message.kind == "morning":  # never in the chat; the widget keeps the last good one and says it failed
        message.status, message.error, message.seen = Message.DONE, code[:40], True
        message.save(update_fields=["status", "error", "seen", "updated_at"])
        return 1
    message.box = seal(message, {**meta, "text": ""})
    message.status, message.error = Message.ERROR, code[:40]
    message.save(update_fields=["box", "status", "error", "updated_at"])
    return 1


def clean_up() -> int:
    """Chat history older than 90 days goes (memory stays); answers left
    running by a stopped process are marked as failed. Called by housekeeping."""
    # Across people: the database lets the assistant role see only such rows (migration 0001).
    now = timezone.now()
    # (the profile of the memory is no chat: it stays as long as the memory, assistant/digest.py)
    gone, _ = (
        Message.objects.filter(created_at__lt=now - timedelta(days=RETENTION_DAYS)).exclude(kind="digest").delete()
    )
    Message.objects.filter(status=Message.RUNNING, updated_at__lt=now - timedelta(minutes=10)).update(
        status=Message.ERROR, error="interrupted", updated_at=now
    )
    return gone


def completion_for(subject_id, max_tokens: int = 200):
    """A model call with the person's key, or None without one."""
    from . import providers

    row = AssistantSettings.objects.filter(subject_id=subject_id).first()
    if row is None or not row.key_set or not row.ciphertext or row.key_status == "rejected":
        return None
    api_key = _api_key(row)
    return lambda system, text: providers.complete(row.provider, api_key, system, text, max_tokens)


INSTRUCTIONS_MOST = 2000
INSTRUCTIONS_REF = "assistant:instructions"


def instructions_of(row) -> str:
    """The person's own general instructions (AssistantSettings.instructions), decrypted; "" without any."""
    from core import notes

    if not row.instructions:
        return ""
    try:
        return str(notes.decrypt(row.instructions, subject_id=row.subject_id, ref=INSTRUCTIONS_REF).get("text", ""))
    except Exception:  # noqa: BLE001 - a key that is gone: no instructions rather than no answer
        return ""


def store_instructions(row, text: str) -> None:
    from core import notes

    text = text.strip()[:INSTRUCTIONS_MOST]
    row.instructions = notes.encrypt({"text": text}, subject_id=row.subject_id, ref=INSTRUCTIONS_REF) if text else {}
    row.save(update_fields=["instructions", "updated_at"])
