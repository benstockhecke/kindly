"""
The assistant in the web process (ADR-0083): the chat at the bottom right
of every page (JSON for assistant.js) and the settings page. The web
process never talks to a provider; it stores the question as a waiting
answer, the assistant process writes the answer, the page polls it.
"""

from __future__ import annotations

import json
from datetime import datetime

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.translation import get_language, gettext_lazy
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from core.rls import ensure_subject

from . import crisis, memory
from .crypto import seal, unseal
from .data import AREAS, DEFAULT_AREAS, PACKAGES, allowed_areas
from .models import CONSENT_VERSION, AssistantSettings, Message
from .morning import config as morning_config
from .morning import has_sleep
from .providers import DEFAULT_EFFORT, DEFAULT_MODELS, EFFORTS, MODELS
from .service import INSTRUCTIONS_MOST, instructions_of, store_instructions

SHOWN = 40  # messages in the chat
MAX_TEXT = 4000
EVENT = "event"  # a turn kindly writes for the person, e.g. "confirmed"; never shown in the chat
PER_DAY = 300  # questions per person and day, against runaway costs

ERRORS = {
    "no_key": gettext_lazy("Please add your API key in the assistant settings first."),
    "no_consent": gettext_lazy("Please agree in the assistant settings first that your data may go to your provider."),
    "key_rejected": gettext_lazy("Your provider rejected the API key. Please check it in the assistant settings."),
    "no_credit": gettext_lazy("There is no credit left with your provider. You can top it up in your account there."),
    "rate_limited": gettext_lazy("Your provider is slowing things down right now. Please try again in a minute."),
    "model_unavailable": gettext_lazy(
        "The chosen model is not available with your provider. Choose the standard model in the assistant settings."
    ),
    "unreachable": gettext_lazy("Your provider cannot be reached right now. Please try again later."),
}
FAILED = gettext_lazy("That did not work. Please try again.")


def allowed(user) -> bool:
    """People, not professional or administration accounts."""
    return user.is_authenticated and not user.accompanies and not user.is_staff


def has_second_factor(user) -> bool:
    """The chat bundles the most sensitive areas: it works only with a second factor (ADR-0083, AST-07)."""
    from allauth.mfa.models import Authenticator
    from allauth.mfa.utils import is_mfa_enabled

    # a real second factor, as accounts.middleware counts it: recovery codes alone are no factor
    return is_mfa_enabled(user, types=[Authenticator.Type.TOTP, Authenticator.Type.WEBAUTHN])


def _person(request, chat: bool = True):
    if not allowed(request.user) or (chat and not has_second_factor(request.user)):
        raise Http404
    ensure_subject(request.user.subject_id)


def settings_of(subject_id) -> AssistantSettings | None:
    return AssistantSettings.for_web().filter(subject_id=subject_id).first()


def _settings_or_new(subject_id) -> AssistantSettings:
    found = settings_of(subject_id)
    if found is None:
        found = AssistantSettings(subject_id=subject_id, areas=list(DEFAULT_AREAS))
        found.save()
        found = settings_of(subject_id)
    return found


def _ready(row) -> bool:
    return bool(row and row.key_set and row.consent_version == CONSENT_VERSION)


# --- The chat --------------------------------------------------------------------------------------


def _out(message: Message) -> dict:
    try:
        box = unseal(message)
    except Exception:  # noqa: BLE001
        box = {}
    out = {
        "id": str(message.uid),
        "role": message.role,
        "kind": message.kind,
        "status": message.status,
        "text": box.get("text", ""),
        "sources": box.get("sources") or [],
        "sent": box.get("sent") or [],
        "at": timezone.localtime(message.created_at).strftime("%H:%M"),
        "seen": message.seen,
    }
    if message.status == Message.ERROR:
        out["error"] = str(ERRORS.get(message.error, FAILED))
    proposal = box.get("proposal")
    if proposal:
        out["proposal"] = {
            **proposal,
            "done": bool(box.get("proposal_done")),
            "declined": bool(box.get("proposal_declined")),
        }
    if box.get("charts"):  # charts computed by kindly at the model's wish (assistant/charts.py)
        out["charts"] = box["charts"]
    if box.get("ask"):  # a question to answer with a tap or a field (ADR-0176)
        out["ask"] = {**box["ask"], "answered": box.get("answered", "")}
    if box.get("actions"):  # what it did in the calendar itself (request, 2026-12-17
        out["actions"] = box["actions"]
    if box.get("stopped") or message.error == "stopped":
        out["stopped"] = True
    if box.get("images"):
        out["images"] = len(box["images"])
    if message.kind == "crisis":
        out["text"] = str(CRISIS_TEXT)
    return out


CRISIS_TEXT = gettext_lazy(
    "It sounds like things are very hard right now. You do not have to get through this alone. Talk to someone now: "
    "the Telefonseelsorge is there day and night, free of charge, on 0800 111 0 111 or 0800 111 0 222 (also as a "
    "chat at telefonseelsorge.de). In acute danger call 112. Your crisis plan is in %(brand)s as well."
)


def chat_state(user) -> dict:
    """The chat as the chat window and the chat widget show it (ADR-0176)."""
    row = settings_of(user.subject_id)
    found = list(
        Message.objects.filter(subject_id=user.subject_id)
        .exclude(kind="nudge", error="nothing")
        # in their widgets only (ADR-0172, ADR-0176); the picture of the start page is no message (ADR-0180)
        .exclude(
            kind__in=["morning", "board", "board_check", "overview", "digest", "recap", EVENT, "advisor"]
        )  # EVENT: kindly's own turn
        .exclude(kind="nudge", status__in=[Message.PENDING, Message.RUNNING])  # shown once written
        .order_by("-created_at")[:SHOWN]
    )
    return {
        "ready": _ready(row),
        "proactive": bool(row and row.proactive),
        "messages": [_out(m) for m in reversed(found)],
        "unseen": sum(1 for m in found if not m.seen),
    }


@login_required
def state(request):
    _person(request)
    return JsonResponse(chat_state(request.user))


def _page(request) -> dict:
    return {k: (request.POST.get(f"page_{k}") or "")[:200] for k in ("path", "title", "heading")}


def send_text(
    request, text: str, reply_to: str = "", page: dict | None = None, pictures: list[str] | None = None
) -> tuple[int, dict]:
    """A message of the person and the waiting answer: (HTTP status, what to answer). For the chat window and the
    chat widget (ADR-0176). ``pictures``: photos, already cleaned (assistant/images.py)."""
    subject_id = request.user.subject_id
    row = settings_of(subject_id)
    if not _ready(row):
        return 409, {"error": str(ERRORS["no_key"] if not (row and row.key_set) else ERRORS["no_consent"])}
    text = (text or "").strip()[:MAX_TEXT]
    if not text and not pictures:
        return 400, {"error": _("Please write something.")}
    today = timezone.localdate()
    if (
        Message.objects.filter(subject_id=subject_id, role=Message.USER, created_at__date=today)
        .exclude(kind=EVENT)
        .count()
        >= PER_DAY
    ):
        return 429, {"error": _("That is enough for today; the chat works again tomorrow.")}
    if (
        Message.objects.filter(
            subject_id=subject_id, role=Message.ASSISTANT, status__in=[Message.PENDING, Message.RUNNING]
        )
        .exclude(kind="advisor")  # the time advisor's short calls (ADR-0191) never hold up the chat
        .exists()
    ):
        return 409, {"error": _("Please wait for the answer.")}
    created = []
    question = Message(subject_id=subject_id, role=Message.USER)
    question.box = seal(question, {"text": text, **({"images": pictures} if pictures else {})})
    question.save()
    created.append(question)
    answered(subject_id, reply_to, text)
    if crisis.acute(text):
        notice = Message(subject_id=subject_id, role=Message.NOTICE, kind="crisis")
        notice.box = seal(notice, {})
        notice.save()
        created.append(notice)
    reply = Message(subject_id=subject_id, role=Message.ASSISTANT, status=Message.PENDING)
    reply.box = seal(reply, {"page": page or {}, "language": get_language() or "de"})
    reply.save()
    created.append(reply)
    return 200, {"messages": [_out(m) for m in created]}


@login_required
@require_POST
def send(request):
    _person(request)
    from . import images

    pictures = []
    for upload in request.FILES.getlist("image")[: images.MOST]:  # photos (request, 2026-12-17
        if upload.size > images.MOST_BYTES:
            return JsonResponse({"error": _("This photo is too large.")}, status=400)
        try:
            pictures.append(images.cleaned(upload.read()))
        except images.NotAPicture:
            return JsonResponse({"error": _("This file is not a photo that can be read.")}, status=400)
    status, answer = send_text(
        request, request.POST.get("text") or "", request.POST.get("reply_to") or "", _page(request), pictures
    )
    return JsonResponse(answer, status=status)


@login_required
@require_POST
def stop(request):
    """The person stops the answer being written (request, 2026-12-17: one waiting is not written at all, one being
    written ends at the next moment the assistant process looks (assistant/service.py)."""
    _person(request)
    return JsonResponse({"stopped": stop_answers(request.user.subject_id)})


def stop_answers(subject_id) -> int:
    """Stops the person's answers waiting or being written in the chat; returns how many (chat window and widget)."""
    from .service import STOP, STOPPED

    answers = Message.objects.filter(subject_id=subject_id, role=Message.ASSISTANT).exclude(
        kind__in=["nudge", "morning", "board_check", "advisor"]
    )
    stopped = answers.filter(status=Message.PENDING).update(
        status=Message.DONE, error=STOPPED, updated_at=timezone.now()
    )
    stopped += answers.filter(status=Message.RUNNING).update(error=STOP, updated_at=timezone.now())
    return stopped


@login_required
def picture(request, uid, number: int):
    """A photo of the person's message, for the chat (assistant/images.py)."""
    _person(request)
    import base64

    from . import images

    found = Message.objects.filter(subject_id=request.user.subject_id, uid=uid, role=Message.USER).first()
    if found is None:
        raise Http404
    try:
        pictures = images.of_message(unseal(found))
    except Exception:  # noqa: BLE001 - unreadable: as if missing
        raise Http404 from None
    if not 0 <= number < len(pictures):
        raise Http404
    response = HttpResponse(base64.b64decode(pictures[number]), content_type="image/jpeg")
    response["Cache-Control"] = "private, max-age=86400"
    return response


@login_required
def message(request, uid):
    _person(request)
    found = Message.objects.filter(subject_id=request.user.subject_id, uid=uid).first()
    if found is None:
        raise Http404
    return JsonResponse(_out(found))


def answered(subject_id, uid, text: str) -> None:
    """A question is answered: it shows the answer, not the buttons any more (ADR-0176). ``uid``: the message, and
    for a question of the assistant's widget its number ("<uid>:<n>")."""
    import uuid

    ident, _sep, number = str(uid or "").partition(":")
    try:
        key = uuid.UUID(ident)
    except ValueError:
        return
    found = Message.objects.filter(subject_id=subject_id, uid=key, role=Message.ASSISTANT).first()
    if found is None:
        return
    box = unseal(found)
    if found.kind == "board" and number.isdigit():
        answers = {**(box.get("answers") or {}), number: text[:200]}
        found.box = seal(found, {**box, "answers": answers})
    elif box.get("ask"):
        found.box = seal(found, {**box, "answered": text[:200]})
    else:
        return
    found.save(update_fields=["box", "updated_at"])


def _blocks(board: dict) -> list[dict]:
    """The blocks of a board; one written before the blocks (cards and one question) in the same form."""
    if isinstance(board.get("blocks"), list):
        return [b for b in board["blocks"] if isinstance(b, dict) and b.get("type")]
    blocks = [{"type": "card", **c} for c in board.get("cards") or [] if isinstance(c, dict)]
    if board.get("ask"):
        blocks.append({"type": "ask", **board["ask"]})
    return blocks


def board_of(subject_id) -> dict | None:
    """What the assistant put on its widget last (ADR-0176): {"id", "title", "blocks", "answers", "until", "at"};
    None without one, or once its time is over."""
    for found in Message.objects.filter(subject_id=subject_id, kind="board", status=Message.DONE).order_by(
        "-created_at"
    )[:3]:
        try:
            box = unseal(found)
        except Exception:  # noqa: BLE001 - an unreadable one is skipped
            continue
        board = box.get("board")
        if not isinstance(board, dict):
            continue
        until = board.get("until") or ""
        if until:
            try:
                ends = timezone.datetime.fromisoformat(until)
            except ValueError:
                ends = None
            if ends is not None:
                ends = ends if timezone.is_aware(ends) else timezone.make_aware(ends)
                if ends < timezone.now():
                    return None
        answers = dict(box.get("answers") or {})
        if box.get("answered") and "0" not in answers:  # a board from before the blocks: its one question
            answers["0"] = box["answered"]
        return {
            "id": str(found.uid),
            "title": board.get("title", ""),
            "blocks": _blocks(board),
            "answers": answers,
            "until": until,
            "at": found.created_at,
            "removed": box.get("removed") if isinstance(box.get("removed"), dict) else {},
        }
    return None


def board_removed(subject_id, entries: list[dict]) -> None:
    """Which appointments of the newest widget the person removed from the calendar with its button (ADR-0182)."""
    found = board_of(subject_id)
    if found is None or not entries:
        return
    row = Message.objects.get(uid=found["id"])
    box = unseal(row)
    removed = {**(box.get("removed") or {}), **{e["ref"]: {"title": e["title"], "when": e["when"]} for e in entries}}
    Message.objects.filter(pk=row.pk).update(box=seal(row, {**box, "removed": removed}))


@login_required
@require_POST
def nudge(request):
    """At most one remark of its own a day, when the start page opens (ADR-0083)."""
    _person(request)
    subject_id = request.user.subject_id
    row = settings_of(subject_id)
    if not _ready(row) or not row.proactive or row.key_status == "rejected":
        return JsonResponse({"started": False})
    today = timezone.localdate()
    if (
        Message.objects.filter(subject_id=subject_id, kind="nudge", created_at__date=today).exists()
        or Message.objects.filter(subject_id=subject_id, status__in=[Message.PENDING, Message.RUNNING]).exists()
    ):
        return JsonResponse({"started": False})
    reply = Message(subject_id=subject_id, role=Message.ASSISTANT, kind="nudge", status=Message.PENDING, seen=False)
    reply.box = seal(reply, {"page": _page(request), "language": get_language() or "de"})
    reply.save()
    return JsonResponse({"started": True, "id": str(reply.uid)})


@login_required
@require_POST
def seen(request):
    _person(request)
    Message.objects.filter(subject_id=request.user.subject_id, seen=False, status=Message.DONE).update(seen=True)
    return JsonResponse({"ok": True})


@login_required
@require_POST
def decline(request, uid):
    """The person says no to a proposal (request, 2026-12-15: nothing happens, and it can no longer be confirmed."""
    _person(request)
    found = Message.objects.filter(subject_id=request.user.subject_id, uid=uid, role=Message.ASSISTANT).first()
    if found is None:
        raise Http404
    box = unseal(found)
    if box.get("proposal") and not box.get("proposal_done"):
        found.box = seal(found, {**box, "proposal_declined": True})
        found.save(update_fields=["box", "updated_at"])
    return JsonResponse(_out(found))


@login_required
@require_POST
def confirm(request, uid):
    """The person confirms what the assistant proposed (it never does it itself); then the assistant goes on by
    itself and says how it went (request, 2026-12-16: "Nach einer Bestätigung durch mich macht der Assistent nicht
    automatisch weiter")."""
    response = _confirm(request, uid)
    if response.status_code != 200:
        return response
    shown = json.loads(response.content)
    follow = follow_up(request.user.subject_id)
    if follow is not None:
        shown["follow"] = _out(follow)
    return JsonResponse(shown)


FOLLOW_UP = (
    "(kindly: the person pressed the button and confirmed your proposal above; how it went is noted there. Tell them "
    "in a sentence or two, and go on with what was planned, if anything is left.)"
)


def follow_up(subject_id) -> Message | None:
    """After a confirmation: a hidden turn of the person's and the assistant's answer to it, waiting for the worker
    (assistant/service.py waits for an action kindly is still carrying out). None when no answer can start."""
    row = settings_of(subject_id)
    if (
        not _ready(row)
        or Message.objects.filter(
            subject_id=subject_id, role=Message.ASSISTANT, status__in=[Message.PENDING, Message.RUNNING]
        )
        .exclude(kind__in=["nudge", "morning", "board_check", "advisor"])
        .exists()
    ):
        return None
    event = Message(subject_id=subject_id, role=Message.USER, kind=EVENT)
    event.box = seal(event, {"text": FOLLOW_UP})
    event.save()
    reply = Message(subject_id=subject_id, role=Message.ASSISTANT, status=Message.PENDING)
    reply.box = seal(reply, {"page": {}, "language": get_language() or "de", "after_confirm": True})
    reply.save()
    return reply


def _confirm(request, uid):
    from health import own
    from health.models import Concept

    _person(request)
    found = Message.objects.filter(subject_id=request.user.subject_id, uid=uid, role=Message.ASSISTANT).first()
    if found is None:
        raise Http404
    box = unseal(found)
    proposal = box.get("proposal") or {}
    if box.get("proposal_declined"):
        return JsonResponse({"error": _("You cancelled this.")}, status=400)
    if proposal.get("kind") == "habit":  # a habit in the person's habit service (ADR-0170)
        from sources import habits_out

        made = None if box.get("proposal_done") else habits_out.request(request.user.subject_id, proposal)
        if made is None:
            return JsonResponse(
                {"error": _("This habit can no longer be created. Check Habitify under Data sources.")},
                status=400,
            )
        found.box = seal(found, {**box, "proposal_done": True, "proposal_action": made.pk})
        found.save(update_fields=["box", "updated_at"])
        return JsonResponse(_out(found))
    if proposal.get("kind") == "hevy":  # a routine or workout in the person's Hevy (ADR-0188)
        from sources import hevy_out

        made = None if box.get("proposal_done") else hevy_out.request(request.user.subject_id, proposal)
        if made is None:
            return JsonResponse(
                {"error": _("This can no longer be saved in Hevy. Ask the assistant again.")}, status=400
            )
        found.box = seal(found, {**box, "proposal_done": True, "proposal_action": made.pk})
        found.save(update_fields=["box", "updated_at"])
        return JsonResponse(_out(found))
    if proposal.get("kind") == "task":  # a task in the person's task service (ADR-0091)
        from sources import todo

        made = None if box.get("proposal_done") else todo.request(request.user.subject_id, proposal)
        if made is None:
            return JsonResponse(
                {"error": _("This task can no longer be created. Check the task service under Data sources.")},
                status=400,
            )
        found.box = seal(found, {**box, "proposal_done": True, "proposal_action": made.pk})
        found.save(update_fields=["box", "updated_at"])
        return JsonResponse(_out(found))
    if proposal.get("kind") == "remove":  # out of the person's calendar (request, 2026-12-15; kindly's own: 2026-12-17)
        from .actions import remove

        # each checked again: the person may have taken the right back
        if box.get("proposal_done") or not remove(request.user.subject_id, list(proposal.get("refs") or [])):
            return JsonResponse(
                {"error": _("These entries are no longer in your calendar, or they cannot be removed.")}, status=400
            )
        found.box = seal(found, {**box, "proposal_done": True})
        found.save(update_fields=["box", "updated_at"])
        return JsonResponse(_out(found))
    if proposal.get("kind") == "change":  # one of kindly's own entries at another time (request, 2026-12-17
        from .actions import change_entry

        done, why = (
            ("", "done before")
            if box.get("proposal_done")
            else change_entry(request.user.subject_id, proposal.get("change") or {})
        )
        if not done:
            return JsonResponse({"error": _("This change is no longer possible. Ask the assistant again.")}, status=400)
        found.box = seal(found, {**box, "proposal_done": True})
        found.save(update_fields=["box", "updated_at"])
        return JsonResponse(_out(found))
    if proposal.get("kind") == "plan":  # an entry in kindly's calendar, at a time checked again now (ADR-0138)
        from .actions import make_entry

        entry, why = (
            (None, "done before") if box.get("proposal_done") else make_entry(request.user.subject_id, proposal)
        )
        if entry is None:
            return JsonResponse({"error": _("This time is no longer free. Ask again for another one.")}, status=400)
        found.box = seal(found, {**box, "proposal_done": True})
        found.save(update_fields=["box", "updated_at"])
        return JsonResponse(_out(found))
    concept = Concept.objects.filter(code=proposal.get("code"), kind="quantity").first()
    allowed_codes = {c.code for items in own.enterable().values() for c in items}
    if box.get("proposal_done") or concept is None or concept.code not in allowed_codes:
        return JsonResponse({"error": _("This entry is no longer possible.")}, status=400)
    from health.priority import area_of

    value = float(proposal["value"])
    if not concept.plausible(value):
        return JsonResponse({"error": _("This entry is no longer possible.")}, status=400)
    day = datetime.fromisoformat(proposal["date"]).date()
    now = timezone.localtime()
    moment = (
        datetime.combine(day, now.time().replace(second=0, microsecond=0))
        if day == now.date()
        else datetime.combine(day, datetime.min.time().replace(hour=8))
    )
    own.save(request, area_of(concept), {concept.code: value}, moment, warn=False, via="assistant")
    found.box = seal(found, {**box, "proposal_done": True})
    found.save(update_fields=["box", "updated_at"])
    return JsonResponse(_out(found))


# --- The settings page ----------------------------------------------------------------------------


MODEL_WORDS = {
    "claude-haiku-5-5": (gettext_lazy("Claude Haiku 5.5"), gettext_lazy("fastest and cheapest, for short questions")),
    "claude-sonnet-5-5": (gettext_lazy("Claude Sonnet 5.5"), gettext_lazy("standard: fast and thorough")),
    "claude-opus-5-5": (gettext_lazy("Claude Opus 5.5"), gettext_lazy("strongest, slower, costs about twice as much")),
    "gpt-6.2-sol": (gettext_lazy("GPT-6.2 Sol"), gettext_lazy("standard")),
    "gpt-6.2-astra": (gettext_lazy("GPT-6.2 Astra"), gettext_lazy("strongest, costs about twice as much")),
}
EFFORT_WORDS = {
    "low": (gettext_lazy("Low"), gettext_lazy("answers quickest; enough for most questions")),
    "medium": (gettext_lazy("Medium"), gettext_lazy("standard: thinks briefly first")),
    "high": (gettext_lazy("High"), gettext_lazy("thinks longer, for questions across many values")),
    "xhigh": (gettext_lazy("Very high"), gettext_lazy("thinks much longer; slow and dearer")),
    "max": (gettext_lazy("Maximum"), gettext_lazy("as long as it needs; can take minutes")),
}


def _model_choices(row) -> list[dict]:
    """The models of the person's provider, fastest first (request, 2026-12-15."""
    from .providers import model_for

    chosen = model_for(row.provider, row.model) if row.provider in MODELS else ""
    return [
        {"value": m, "name": MODEL_WORDS[m][0], "hint": MODEL_WORDS[m][1], "checked": m == chosen}
        for m in MODELS.get(row.provider, [])
    ]


def _effort_choices(row) -> list[dict]:
    from .providers import effort_for

    chosen = effort_for(row.effort)
    return [{"value": e, "name": n, "hint": h, "checked": e == chosen} for e, (n, h) in EFFORT_WORDS.items()]


class KeyForm(forms.Form):
    provider = forms.ChoiceField(
        label=gettext_lazy("Provider"), choices=AssistantSettings.PROVIDERS, widget=forms.RadioSelect
    )
    api_key = forms.CharField(
        label=gettext_lazy("API key"),
        max_length=300,
        strip=True,
        widget=forms.PasswordInput(render_value=False, attrs={"autocomplete": "off"}),
    )

    def clean_api_key(self):
        key = self.cleaned_data["api_key"]
        if len(key) < 20 or " " in key:
            raise forms.ValidationError(_("This does not look like an API key. Please copy it again."))
        return key


@login_required
def settings_page(request):
    _person(request, chat=False)
    subject_id = request.user.subject_id
    row = _settings_or_new(subject_id)
    action = request.POST.get("action") if request.method == "POST" else None
    form = KeyForm(initial={"provider": row.provider})
    if action == "key":
        form = KeyForm(request.POST)
        if form.is_valid():
            from .service import store_key

            row.provider = form.cleaned_data["provider"]
            if row.model and row.model not in MODELS[row.provider]:
                row.model = ""
            store_key(row, form.cleaned_data["api_key"])
            row.save(
                update_fields=[
                    "provider",
                    "model",
                    "key_id",
                    "ciphertext",
                    "key_hint",
                    "key_status",
                    "key_set",
                    "updated_at",
                ]
            )
            messages.success(request, _("Saved. The assistant is ready; try it with the button at the bottom right."))
            return redirect("assistant:settings")
    elif action == "remove_key":
        row.key_id, row.ciphertext, row.key_hint, row.key_status, row.key_set = "", None, "", "", False
        row.save(update_fields=["key_id", "ciphertext", "key_hint", "key_status", "key_set", "updated_at"])
        messages.success(request, _("The API key is deleted. The assistant is switched off."))
        return redirect("assistant:settings")
    elif action == "areas":
        chosen = [a for a in request.POST.getlist("area") if a in AREAS]
        row.areas = chosen
        row.proactive = request.POST.get("proactive") == "on"
        if request.POST.get("model") in MODELS.get(row.provider, []):
            row.model = "" if request.POST["model"] == DEFAULT_MODELS[row.provider] else request.POST["model"]
        if request.POST.get("effort") in EFFORTS:
            row.effort = "" if request.POST["effort"] == DEFAULT_EFFORT else request.POST["effort"]
        row.save(update_fields=["areas", "proactive", "model", "effort", "updated_at"])
        messages.success(request, _("Saved."))
        return redirect("assistant:settings")
    elif action == "advisor_revoke":  # take an outside advisor's access back (ADR-0191)
        _revoke_advisors(request.user, request.POST.get("app") or "")
        messages.success(request, _("The access is taken back."))
        return redirect(f"{request.path}#advisor")
    elif action == "calendars":  # which calendars it may read and write (request, 2026-12-16, within kindly's own
        from . import calendars

        known = calendars.known(subject_id)
        read, write = set(request.POST.getlist("cal_read")), set(request.POST.getlist("cal_write"))
        row.calendars = {
            "read": [c["key"] for c in known if c["read"] and c["key"] in read],
            "write": [c["key"] for c in known if c["write"] and c["key"] in write],
            # full rights: it enters, changes and removes without asking (request, 2026-12-17; assistant/actions.py)
            "auto": request.POST.get("cal_auto") == "on",
        }
        row.save(update_fields=["calendars", "updated_at"])
        messages.success(request, _("Saved."))
        return redirect(f"{request.path}#calendars")
    elif action == "morning":
        from . import morning as morning_analysis
        from .rhythm import hours_of

        was = morning_analysis.config(row)["on"]
        row.morning = {
            **morning_analysis.cleaned(request.POST),
            "board_hours": hours_of(row.morning),  # set in the widget's settings (assistant/rhythm.py)
            "language": get_language() or "de",
        }
        row.save(update_fields=["morning", "updated_at"])
        messages.success(request, _("Saved."))
        # just switched on: offer to put the widget on the start page (home is a layer above, ADR-0098)
        return redirect(f"{request.path}{'?switched_on=1' if row.morning['on'] and not was else ''}#morning")
    elif action == "instructions":
        store_instructions(row, request.POST.get("instructions") or "")
        messages.success(request, _("Saved."))
        return redirect(f"{request.path}#instructions")
    elif action == "memory_change":
        text = "" if request.POST.get("delete") else (request.POST.get("text") or "").strip()
        memory.change(subject_id, request.POST.get("id", ""), text)
        messages.success(request, _("Changed.") if text else _("Deleted."))
        return redirect(f"{request.path}#memory")
    elif action == "consent":
        if request.POST.get("agree"):
            row.consent_version, row.consent_at = CONSENT_VERSION, timezone.now()
            row.save(update_fields=["consent_version", "consent_at", "updated_at"])
            messages.success(request, _("Thank you. The assistant may now send data to your provider."))
        else:
            messages.error(request, _("Please tick the box to agree."))
        return redirect("assistant:settings")
    elif action == "consent_withdraw":
        row.consent_version, row.consent_at = "", None
        row.save(update_fields=["consent_version", "consent_at", "updated_at"])
        messages.success(request, _("Withdrawn. The assistant sends nothing any more."))
        return redirect("assistant:settings")
    elif action == "memory_keep":
        memory.keep(subject_id, request.POST.get("id", ""))
        messages.success(request, _("Kept. The assistant may use it from now on."))
        return redirect(f"{request.path}#memory")
    elif action == "memory_pin":
        memory.pin(subject_id, request.POST.get("id", ""), request.POST.get("pin") == "1")
        return redirect(f"{request.path}#memory")
    elif action == "profile_change":
        from . import digest

        text = "" if request.POST.get("delete") else (request.POST.get("text") or "").strip()
        digest.set_profile(subject_id, text)
        messages.success(request, _("Changed.") if text else _("Deleted."))
        return redirect(f"{request.path}#memory")
    elif action == "memory_clear":
        from . import digest
        from .models import Memory

        Memory.objects.filter(subject_id=subject_id).delete()
        digest.forget_profile(subject_id)
        messages.success(request, _("The memory is empty."))
        return redirect(f"{request.path}#memory")
    elif action == "chat_clear":
        Message.objects.filter(subject_id=subject_id).delete()
        messages.success(request, _("The chat history is deleted."))
        return redirect("assistant:settings")
    chosen = set(row.areas or [])
    offered = allowed_areas(
        AREAS, subject_id
    )  # areas with a likely medical purpose only with the operator's switch (AP 4)
    packages = [
        {
            "p": p,
            "areas": [{"a": AREAS[k], "on": k in chosen} for k in p.areas if k in offered],
            "on": sum(1 for k in p.areas if k in chosen and k in offered),
        }
        for p in PACKAGES
    ]
    packages = [x for x in packages if x["areas"]]
    return render(
        request,
        "assistant/settings.html",
        {
            "row": row,
            "form": form,
            "packages": packages,
            "memory": memory.entries(subject_id),
            "condensed": _profile(subject_id),
            "second_factor": has_second_factor(request.user),
            "consented": row.consent_version == CONSENT_VERSION,
            "models": _model_choices(row),
            "efforts": _effort_choices(row),
            "detailed": request.user.view_mode != "simple",
            "chat_count": Message.objects.filter(subject_id=subject_id).count(),
            "instructions": instructions_of(row),
            "instructions_most": INSTRUCTIONS_MOST,
            "morning": morning_config(row),
            "morning_sleep": has_sleep(subject_id),
            "morning_switched_on": request.GET.get("switched_on") == "1" and morning_config(row)["on"],
            "calendars": _calendar_choices(subject_id, row),
            "calendar_auto": isinstance(row.calendars, dict) and row.calendars.get("auto") is True,
            "advisors": _advisors(request.user),
            "mcp_url": request.build_absolute_uri("/mcp").replace("http://", "https://"),
            "advisor_log": _advisor_log(subject_id),
            "calendar_area": "calendar" in chosen,
        },
    )


def _advisors(user) -> list[dict]:
    """The outside advisors that can get in (ADR-0191): one per client with a live token."""
    from oauth2_provider.models import get_access_token_model, get_refresh_token_model

    now = timezone.now()
    found: dict = {}
    for t in get_access_token_model().objects.filter(user=user, expires__gt=now).select_related("application"):
        if t.application_id:
            found.setdefault(t.application_id, {"id": t.application_id, "name": t.application.name, "since": t.created})
    for t in get_refresh_token_model().objects.filter(user=user, revoked__isnull=True).select_related("application"):
        if t.application_id:
            item = found.setdefault(
                t.application_id, {"id": t.application_id, "name": t.application.name, "since": t.created}
            )
            item["since"] = min(item["since"], t.created)
    return sorted(found.values(), key=lambda x: x["since"])


def _revoke_advisors(user, app: str) -> None:
    from oauth2_provider.models import get_access_token_model, get_grant_model, get_refresh_token_model

    for model in (get_refresh_token_model(), get_access_token_model(), get_grant_model()):
        found = model.objects.filter(user=user)
        if app.isdigit():
            found = found.filter(application_id=int(app))
        found.delete()


def _advisor_log(subject_id) -> list[dict]:
    from . import advisor

    shown = []
    for item in advisor.log_for(subject_id)[:40]:
        if item["tool"] == "guidance":
            what = _("Read the view of %(day)s") % {"day": item.get("date", "")}
        elif item["tool"] == "check":
            what = ", ".join(i.get("title", "") for i in item.get("items") or [])[:160]
        elif item["tool"] == "ask":
            what = f"{item.get('question', '')} → {item.get('answer', '')}"[:300]
        else:
            what = ""
        shown.append({**item, "what": what})
    return shown


def _calendar_choices(subject_id, row) -> list[dict]:
    """Each calendar kindly can read or write, with what the person lets the assistant do there."""
    from . import calendars

    stored = row.calendars if isinstance(row.calendars, dict) else {}
    read, write = set(stored.get("read") or []), set(stored.get("write") or [])
    return [
        {
            **c,
            "own": c["key"] == calendars.OWN,
            "reading": c["read"] and (c["key"] in read or (c["key"] == calendars.OWN and c["key"] in write)),
            "writing": c["write"] and c["key"] in write,
        }
        for c in calendars.known(subject_id)
    ]


def _profile(subject_id) -> dict:
    """The condensed profile for the settings page (ADR-0183): its text and how many entries it holds."""
    from . import digest

    found = digest.profile(subject_id)
    return {"text": found.get("text", ""), "n": len(found.get("ids") or []), "days": digest.FRESH_DAYS}
