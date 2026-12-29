"""
How often the assistant looks at its widget on the start page (request, 2026-12-17: "jede Stunde, alle paar Stunden …";
"soll eher als Option für den Assistenten dienen … es muss nicht zwanghaft neu gebaut werden, aber der Assistent
sollte in dem Intervall einmal prüfen").

The person chooses in the widget's settings: every 1, 2, 3, 6 or 12 hours, or only with the morning analysis (24).
Home, a layer above, hands the choice down into the morning settings (``board_hours``), since the assistant process
may not read the start page (ADR-0098).

A check is a quiet turn of its own (kind CHECK): the assistant with everything it has, asked to look at its widget.
If it still fits it calls ``keep_board`` and the check is noted on the widget; otherwise ``set_board``. Checks run
only in the day: after today's morning analysis and before EVENING, never while another answer runs, at most
MOST_A_DAY a day; only for people who have a widget. Each check is one call to the person's provider.
"""

from __future__ import annotations

import logging
from datetime import datetime, time, timedelta

from django.utils import timezone

from .crypto import seal, unseal
from .models import AssistantSettings, Message

logger = logging.getLogger("kindly.assistant")

CHECK = "board_check"
HOURS = (1, 2, 3, 6, 12, 24)  # 24: only with the morning analysis
DEFAULT_HOURS = 24
EVENING = time(22, 0)
MOST_A_DAY = 16
ASKED = "(kindly asks you to look at your widget on the start page now, as described in the system text.)"


def hours_of(raw: dict | None) -> int:
    value = (raw or {}).get("board_hours")
    return value if value in HOURS and not isinstance(value, bool) else DEFAULT_HOURS


def board_hours(subject_id) -> int:
    """The person's choice; one column, readable by the web and the assistant process alike."""
    raw = AssistantSettings.objects.filter(subject_id=subject_id).values_list("morning", flat=True).first()
    return hours_of(raw)


def keep_board_hours(subject_id, hours: int) -> None:
    """From the widget's settings (home): stored with the morning analysis's settings."""
    if hours not in HOURS:
        return
    row = AssistantSettings.for_web().filter(subject_id=subject_id).first()
    if row is None:
        return
    row.morning = {**(row.morning or {}), "board_hours": hours}
    row.save(update_fields=["morning", "updated_at"])


def _newest(subject_id):
    return (
        Message.objects.filter(subject_id=subject_id, kind="board", status=Message.DONE).order_by("-created_at").first()
    )


def looked(subject_id) -> datetime | None:
    """When the assistant last built its widget or checked that it still fits; None without a widget."""
    newest = _newest(subject_id)
    if newest is None:
        return None
    try:
        checked = unseal(newest).get("checked") or ""
        checked = datetime.fromisoformat(checked) if checked else None
    except Exception:  # noqa: BLE001 - unreadable: as built
        checked = None
    return max(newest.created_at, checked) if checked else newest.created_at


def checked(subject_id) -> None:
    """The assistant looked and keeps the widget: noted on it, so the next check counts from now."""
    newest = _newest(subject_id)
    if newest is None:
        return
    newest.box = seal(newest, {**unseal(newest), "checked": timezone.now().isoformat()})
    newest.save(update_fields=["box", "updated_at"])


def due(subject_id, now: datetime | None = None) -> bool:
    """Whether a check during the day is due now (the morning analysis looks at the widget anyway)."""
    from .morning import _local_now, _today

    hours = board_hours(subject_id)
    if hours >= 24:
        return False
    now = now or _local_now(subject_id)
    if now.time() >= EVENING:
        return False
    last = looked(subject_id)
    if last is None:  # no widget: the assistant builds one when it has something for it
        return False
    if now - last < timedelta(hours=hours):
        return False
    if not _today(subject_id, now).filter(status=Message.DONE).exists():  # the day starts with the morning
        return False
    if Message.objects.filter(subject_id=subject_id, status__in=[Message.PENDING, Message.RUNNING]).exists():
        return False
    start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return Message.objects.filter(subject_id=subject_id, kind=CHECK, created_at__gte=start_of_day).count() < MOST_A_DAY


def schedule() -> int:
    """Start the checks that are due (the assistant process, every minute)."""
    from core.rls import subject_context

    started = 0
    for subject_id in AssistantSettings.objects.filter(morning__on=True).values_list("subject_id", flat=True):
        try:
            with subject_context(subject_id):
                row = AssistantSettings.objects.filter(subject_id=subject_id).first()
                if row is None or not row.key_set or not due(subject_id):
                    continue
                check = Message(
                    subject_id=subject_id, role=Message.ASSISTANT, kind=CHECK, status=Message.PENDING, seen=True
                )
                check.box = seal(check, {"language": (row.morning or {}).get("language", "de")})
                check.save()
                started += 1
        except Exception as error:  # noqa: BLE001 - one person's trouble never stops the others
            logger.warning("widget check not started: %s", type(error).__name__)
    return started


def task(subject_id) -> str:
    """The instruction for a check: look at the widget, keep it or build it anew."""
    return (
        "This turn is a check of your widget on the person's start page, which the person asked for every "
        f"{board_hours(subject_id)} hours. Read it with get_board and look at what changed since (new values, the "
        "calendar, the chat). If it still fits, call keep_board and nothing else; if not, build it anew with "
        "set_board: keep what still holds, leave out what is past or done and fields whose reason is gone. No text "
        "for the person: nobody reads this turn."
    )


def rhythm_line(subject_id) -> str:
    """For the system text of every turn: how often the person wants the widget looked at."""
    hours = board_hours(subject_id)
    if hours >= 24:
        return " You look at your widget with the morning analysis; in between change it only when something important changed or the person asks."
    return (
        f" kindly asks you to look at your widget every {hours} hours during the day; in between change it only when "
        "something important changed or the person asks."
    )
