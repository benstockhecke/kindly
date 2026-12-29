"""
The assistant's chat for the app (ADR-0176): the chat widget on the start page reads and sends here, the chat window
of the pages through assistant/views.py; both use the same functions. Questions the assistant asks (``ask_person``)
come with their answers to tap or their field; an answer goes as the person's next message.
"""

from __future__ import annotations

from typing import Literal

from django.http import Http404
from django.urls import reverse
from ninja import Router, Schema
from ninja.errors import HttpError

router = Router(tags=["assistant"])


class Ask(Schema):
    question: str
    answer: Literal["choice", "text", "number"]
    options: list[str]
    unit: str
    answered: str  # "": not yet


class ChatChart(Schema):
    title: str
    chart: dict  # what analysis.boards.compute gives for one chart
    periods: list[dict]


class ChatMessage(Schema):
    id: str
    role: Literal["user", "assistant", "notice"]
    kind: str
    status: str  # "pending", "running", "done", "error"
    text: str
    at: str  # "14:05"
    error: str = ""
    ask: Ask | None = None
    proposal: bool = False  # it offers something to confirm: in the chat window
    charts: list[ChatChart] = []  # drawn by the site's chart library (assistant/charts.py)
    actions: list[str] = []  # what it did in the calendar itself, with full rights (request, 2026-12-17
    stopped: bool = False  # the person stopped it while it was written


class Chat(Schema):
    ready: bool
    messages: list[ChatMessage]
    settings: str


class ChatIn(Schema):
    text: str
    reply_to: str = ""


class Sent(Schema):
    messages: list[ChatMessage]
    error: str = ""


def _shown(found: dict) -> dict:
    ask = found.get("ask")
    return {
        **{k: found.get(k, "") for k in ("id", "role", "kind", "status", "text", "at", "error")},
        "ask": {**ask, "options": ask.get("options") or [], "unit": ask.get("unit") or ""} if ask else None,
        "proposal": bool(found.get("proposal")),
        "charts": found.get("charts") or [],
        "actions": found.get("actions") or [],
        "stopped": bool(found.get("stopped")),
    }


def _person(request):
    from .views import _person as check

    try:
        check(request)
    except Http404:
        raise HttpError(403, "the assistant needs a second factor") from None


@router.get("/chat", response=Chat, operation_id="assistant_chat")
def chat(request):
    from .views import chat_state

    _person(request)
    found = chat_state(request.user)
    return {
        "ready": found["ready"],
        "messages": [_shown(m) for m in found["messages"][-12:]],
        "settings": reverse("assistant:settings"),
    }


@router.post("/chat", response=Sent, operation_id="assistant_send")
def send(request, data: ChatIn):
    from .views import send_text

    _person(request)
    status, answer = send_text(request, data.text, data.reply_to, {"path": "/", "title": "", "heading": ""})
    return {"messages": [_shown(m) for m in answer.get("messages", [])], "error": answer.get("error", "")}


class Stopped(Schema):
    stopped: int  # how many answers were stopped


@router.post("/chat/stop", response=Stopped, operation_id="assistant_stop")
def stop(request):
    """Stops the answer being written (request, 2026-12-17."""
    from .views import stop_answers

    _person(request)
    return {"stopped": stop_answers(request.user.subject_id)}
