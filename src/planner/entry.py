"""
Reading, sealing and showing an entry of the calendar (ADR-0045), the same
for the person and for a professional who suggests one (ADR-0046).
"""

from __future__ import annotations

from datetime import date, datetime

from django.utils.translation import gettext as _

from core import notes

from .models import KINDS, PlanEntry

MAX_TITLE, MAX_NOTE = 200, 1000


def ref(entry) -> str:
    return f"plan-{entry.uid}"


def text(entry) -> dict:
    try:
        return notes.decrypt(entry.box, subject_id=entry.subject_id, ref=ref(entry))
    except Exception:  # noqa: BLE001 - shown as unreadable, never breaks the page
        return {"title": "–", "note": ""}


def seal(entry: PlanEntry, title: str, note: str, extra: dict | None = None) -> None:
    """``extra``: for the assistant's trainings (ADR-0191) the details that go into the calendar ("details") and the
    refs of the appointments it goes alongside ("alongside")."""
    entry.box = notes.encrypt(
        {"title": title[:MAX_TITLE], "note": note[:MAX_NOTE], **(extra or {})},
        subject_id=entry.subject_id,
        ref=ref(entry),
    )


def clock(value):
    try:
        return datetime.strptime(value, "%H:%M").time() if value else None
    except ValueError:
        return None


def read(post) -> tuple[dict | None, str]:
    """The fields of the form for an entry: (fields, "") or (None, error)."""
    title = (post.get("title") or "").strip()
    try:
        day = date.fromisoformat(post.get("day") or "")
    except ValueError:
        day = None
    if not title or day is None:
        return None, _("Please give a title and a day.")
    start, end = clock(post.get("start")), clock(post.get("end"))
    if start is None:
        end = None
    elif end is not None and end <= start:
        return None, _("The end must be after the start.")
    return {
        "title": title,
        "note": (post.get("note") or "").strip(),
        "day": day,
        "start": start,
        "end": end,
        "weekly": post.get("weekly") == "on",
        "kind": post.get("kind") if post.get("kind") in dict(KINDS) else "other",
    }, ""
