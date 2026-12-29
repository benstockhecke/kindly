"""Questionnaires (ADR-0050): choose, fill in, see the course."""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from core import brand, spa
from core.rls import ensure_subject
from reminders.models import Reminder

from . import service as S
from .instruments import INSTRUMENTS, options, say

INTERVALS = (7, 14, 30)


def _instrument(request, key):
    instrument = INSTRUMENTS.get(key)
    if instrument is None or instrument not in S.available(request.user):
        raise Http404
    return instrument


def _reminder(subject_id, key):
    return Reminder.objects.filter(subject_id=subject_id, kind="questionnaire", ref__startswith=f"{key}:").first()


def remind(request, key: str, days: str) -> bool:
    """Sets the reminder of one questionnaire to every ``days`` days, or removes it ("" or anything else); False
    when the person has no such questionnaire. What there is to say goes to the messages."""
    instrument = INSTRUMENTS.get(key)
    if instrument is None or instrument not in S.available(request.user):
        return False
    subject_id = request.user.subject_id
    found = _reminder(subject_id, instrument.key)
    if days and str(days).isdigit() and int(days) in INTERVALS:
        found = found or Reminder(subject_id=subject_id, kind="questionnaire", times=["19:00"])
        found.ref = f"{instrument.key}:{days}"
        found.save()
        messages.success(request, _("%(brand)s reminds you when it is time again."))
    elif found:
        found.delete()
        messages.success(request, _("No more reminders for this questionnaire."))
    return True


def overview(user) -> dict:
    """The person's questionnaires with the last score and the reminder; for the API."""
    rows = []
    for instrument in S.available(user):
        history = S.history(user.subject_id, instrument.key, limit=2)
        reminder = _reminder(user.subject_id, instrument.key)
        last = history[0] if history else None
        rows.append(
            {
                "key": instrument.key,
                "title": str(say(instrument.title)),
                "last": {k: last[k] for k in ("day", "score", "band")} if last else None,
                "every": int(reminder.ref.partition(":")[2]) if reminder else None,
            }
        )
    return {"rows": rows, "intervals": list(INTERVALS)}


def form(user, key: str) -> dict | None:
    """The questions of one questionnaire; None when the person has no such questionnaire."""
    instrument = INSTRUMENTS.get(key)
    if instrument is None or instrument not in S.available(user):
        return None
    return {
        "key": instrument.key,
        "name": str(instrument.name),
        "title": str(say(instrument.title)),
        "intro": str(say(instrument.intro)),
        "citation": instrument.citation,
        "items": [
            {
                "key": str(i.key),
                "text": str(say(i.text)),
                "days": i.days or None,
                "options": [] if i.days else [{"value": v, "label": str(say(t))} for v, t in options(instrument, i)],
            }
            for i in instrument.items
        ],
    }


def answer(request, key: str, post) -> bool | None:
    """Stores a filled-in questionnaire from ``post`` ("item-<key>" each); False when an answer is missing (said
    in the messages), None when the person has no such questionnaire. For the page's form and the API."""
    instrument = INSTRUMENTS.get(key)
    if instrument is None or instrument not in S.available(request.user):
        return None
    answers = S.read_answers(instrument, post)
    if answers is None:
        messages.error(request, _("Please answer every question."))
        return False
    S.submit(request.user.subject_id, instrument.key, answers)
    return True


def _change_text(latest: dict) -> str:
    """How the score changed against the time before, in the product's words; "" without a time before."""
    if latest.get("change") is None:
        return ""
    points = {"n": f"{latest['change']:+d}"}
    if not latest["clear"]:
        return _("About the same as last time (%(n)s points; small changes are normal).") % points
    if latest["change"] < 0:
        return _("Clearly fewer complaints than last time (%(n)s points).") % points
    return (
        _(
            "Clearly more complaints than last time (%(n)s points). If this lasts, please talk about it with someone "
            "you trust or your doctor."
        )
        % points
    )


def outcome_of(request, key: str) -> dict | None:
    """The result of one questionnaire: the latest score with what it says about the change, the course, the
    last answers, and the line to help when the safety question was answered. For the API."""
    from django.template.loader import render_to_string
    from django.utils import formats

    instrument = INSTRUMENTS.get(key)
    if instrument is None or instrument not in S.available(request.user):
        return None
    user = request.user
    history = S.history(user.subject_id, instrument.key)
    answers = S.recent_answers(user.subject_id, instrument.key) or {}
    latest = history[0] if history else None
    printed = ""
    if latest:
        day = formats.date_format(latest["day"], "SHORT_DATE_FORMAT")
        printed = f"{user.official_name or user.email} · " + _("from %(brand)s, as of %(today)s") % {
            "brand": brand.name(),
            "today": day,
        }
    return {
        "key": instrument.key,
        "title": str(say(instrument.title)),
        "maximum": instrument.maximum,
        "unit": str(say(instrument.unit)) if instrument.unit else "",
        "citation": instrument.citation,
        "latest": {k: latest[k] for k in ("day", "score", "band")} if latest else None,
        "change": _change_text(latest) if latest else "",
        "bands": bool(latest and latest["band"]),
        "history": [{k: h[k] for k in ("day", "score", "band")} for h in history],
        "answers": [
            {"text": str(say(i.text)), "answer": str(_answer(instrument, i, answers.get(i.key)) or "")}
            for i in instrument.items
        ]
        if answers
        else [],
        "help": render_to_string("mind/_help.html", request=request).strip()
        if instrument.safety and answers.get(instrument.safety)
        else "",
        "printed": printed,
    }


def _page(request, key):
    if INSTRUMENTS.get(key) is None or INSTRUMENTS[key] not in S.available(request.user):
        raise Http404
    ensure_subject(request.user.subject_id)
    return _PAGE(request, key)


_PAGE = spa.shell("questionnaires", gettext_lazy("Questionnaires"))


@login_required
def index(request):
    """The questionnaires are pages of the app (ADR-0162). A form posted here, as pages that have not moved do,
    sets the reminder the same way."""
    ensure_subject(request.user.subject_id)
    if request.method != "POST":
        return _PAGE(request)
    if not remind(request, request.POST.get("key") or "", request.POST.get("every") or ""):
        raise Http404
    back = request.POST.get("next") or ""
    return redirect(back if back.startswith("/") and not back.startswith("//") else "questionnaires:index")


@login_required
def fill(request, key):
    if request.method != "POST":
        return _page(request, key)
    ensure_subject(request.user.subject_id)
    stored = answer(request, key, request.POST)
    if stored is None:
        raise Http404
    return redirect("questionnaires:result" if stored else "questionnaires:fill", key=key)


@login_required
def result(request, key):
    return _page(request, key)


for _view in (index, fill, result):
    _view.spa_frame = "questionnaires"  # type: ignore[attr-defined]  # addresses of the app (core.spa.routes)


def _answer(instrument, item, value):
    if item.days:
        return _("%(n)s days") % {"n": value} if value is not None else None
    return dict((v, say(t)) for v, t in options(instrument, item)).get(value)
