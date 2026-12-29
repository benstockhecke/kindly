"""
Kinds of reminders (ADR-0048). Each kind says what a reminder is about, where
it leads and whether an occurrence is already done (e.g. the diary has an
entry since shortly before the time). Other apps register their kinds
(medication, plan tasks, questionnaires) in their ``ready``.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from django.urls import reverse
from django.utils.translation import gettext_lazy as _


@dataclass(frozen=True)
class Kind:
    key: str
    label: object
    title: Callable  # (reminder) -> str
    url: Callable  # (reminder) -> str
    done: Callable | None = None  # (reminder, day, "HH:MM") -> bool
    own: bool = False  # the person creates it on the reminders page
    on_done: Callable | None = None  # (reminder, day, "HH:MM"): the thing records it itself


KINDS: dict[str, Kind] = {}


def register(kind: Kind) -> None:
    KINDS[kind.key] = kind


def _own_title(reminder) -> str:
    from core import notes

    try:
        return notes.decrypt(reminder.box, subject_id=reminder.subject_id, ref=f"rem-{reminder.uid}")["title"]
    except Exception:  # noqa: BLE001
        return "–"


def register_own() -> None:
    """The person's own reminders; after the diary's check-in (mind registers it first, ADR-0098)."""
    register(Kind("own", _("Own reminder"), _own_title, lambda r: reverse("reminders:index"), None, own=True))


# The module each kind of reminder belongs to: paused while it is off (ADR-0058).
REMINDER_MODULE = {"medication": "meds", "task": "plan", "questionnaire": "questionnaires", "checkin": "diary"}


def follow_modules(subject_id, on: set[str]) -> None:
    """core.modules.modules_changed: reminders of modules switched off pause."""
    from .models import Reminder

    for kind, module in REMINDER_MODULE.items():
        Reminder.objects.filter(subject_id=subject_id, kind=kind).update(module_paused=module not in on)
