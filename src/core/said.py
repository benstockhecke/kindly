"""
What a step said to the person (Django's messages), for the API (ADR-0162): the pages show them after a reload,
the app gets them with the answer to its call. One place writes them (the views' own functions), so page and app
say the same, also the calm pointer to help after a diary entry.

``html`` marks a text the server built as safe HTML (``format_html``: telephone links, the way to the crisis
plan); everything else is plain text.
"""

from __future__ import annotations

from typing import Literal

from django.contrib import messages
from django.utils.safestring import SafeData
from ninja import Schema


class Said(Schema):
    level: Literal["success", "info", "warning", "error"]
    text: str
    html: bool
    # the form field a refusal is about (``refuse``): the app marks it and keeps what was typed (request, 2026-12-13
    field: str | None = None


FIELD = "field:"


def refuse(request, text, field: str = "") -> None:
    """A refused form: the message, and the field it is about, so the page can mark it."""
    messages.error(request, text, extra_tags=f"{FIELD}{field}" if field else "")


class Outcome(Schema):
    """The answer to a changing call: whether it was stored, and what to tell the person."""

    saved: bool
    said: list[Said]


def drain(request) -> list[dict]:
    """The messages this request added, taken out again so that no page shows them a second time. Messages that
    waited from before (a page has not shown them yet) stay where they are: they are not this call's to tell."""
    storage = messages.get_messages(request)
    queued = getattr(storage, "_queued_messages", None)  # Django's store keeps the new ones apart from the loaded
    if queued is None:
        return []
    found = []
    for message in queued:
        level = message.level_tag if message.level_tag in ("success", "info", "warning", "error") else "info"
        tags = (message.extra_tags or "").split()
        field = next((tag.removeprefix(FIELD) for tag in tags if tag.startswith(FIELD)), None)
        found.append(
            {
                "level": level,
                "text": str(message.message),
                "html": isinstance(message.message, SafeData),
                "field": field,
            }
        )
    queued.clear()
    return found


def outcome(request) -> dict:
    said = drain(request)
    return {"saved": not any(s["level"] == "error" for s in said), "said": said}
