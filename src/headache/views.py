"""Headache diary (Zielgruppen Z3, ADR-0125)."""

from __future__ import annotations

from datetime import date, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from core import spa
from core.rls import ensure_subject

from . import service as S
from .mappers import EFFECTS, KINDS, SYMPTOMS


def _day(value, today: date) -> date:
    try:
        day = date.fromisoformat(value or "")
    except ValueError:
        return today
    return min(max(day, today - timedelta(days=60)), today)


def _number(value, low, high):
    from core.numbers import parse_decimal

    n = parse_decimal(value or "")
    return n if n is not None and low <= n <= high else None


def act(request, post) -> date:
    """Notes an attack of a day from the form's fields, or removes one ("remove", "index"); the day it was
    about. What there is to say goes to the messages. For the page's form and the API."""
    subject_id = request.user.subject_id
    day = _day(post.get("day"), timezone.localdate())
    if post.get("action") in ("free", "not_free"):
        if S.mark_free(subject_id, day, post.get("action") == "free"):
            messages.success(request, _("Noted: no headache.") if post.get("action") == "free" else _("Taken back."))
        else:
            messages.error(request, _("This day has an attack."))
        return day
    if post.get("action") == "remove":
        try:
            S.remove_attack(subject_id, day, int(post.get("index") or -1))
        except ValueError:
            return day
        messages.success(request, _("Removed."))
        return day
    effect = post.get("effect")
    ok = S.add_attack(
        subject_id,
        day,
        {
            "start": (post.get("start") or "")[:5],
            "hours": _number(post.get("hours"), 0, 72),
            "strength": _number(post.get("strength"), 0, 10),
            "kind": post.get("kind"),
            "symptoms": post.getlist("symptom"),
            "med": post.get("med") or "",
            "effect": int(effect) if effect in ("0", "1", "2", "3") else None,
        },
    )
    if ok:
        messages.success(request, _("Saved."))
    else:
        messages.error(request, _("Please give the strength from 0 to 10."))
    return day


HINTS = {
    ("sleep", True): gettext_lazy("In the nights before attacks you slept longer than in other nights."),
    ("sleep", False): gettext_lazy("In the nights before attacks you slept less than in other nights."),
    ("stress", True): gettext_lazy("On the days before attacks you noted more stress than on other days."),
    ("stress", False): gettext_lazy("On the days before attacks you noted less stress than on other days."),
    ("pressure", None): gettext_lazy("On days with attacks the air pressure changed more than on other days."),
    ("bleeding", None): gettext_lazy("Attacks came more often on days of your period."),
}


def _attack_text(a: dict) -> str:
    from core.numbers import shown
    from health.units import minutes_text

    parts = [a["start"]] if a.get("start") else []
    parts.append(_("strength %(s)s") % {"s": shown(a["strength"], 0)})
    if a.get("hours"):
        parts.append(minutes_text(float(a["hours"]) * 60))
    return " · ".join(parts)


def diary(user, wanted: str = "") -> dict:
    """The headache diary for the API (Zielgruppen Z3): the attacks of the chosen day, the months counted plainly,
    the last two weeks, and what the form offers. No assessment, no forecast."""
    from django.utils import formats

    from core.numbers import shown
    from health.units import minutes_text
    from meds.models import Medication
    from meds.service import label

    subject_id = user.subject_id
    today = timezone.localdate()
    day = _day(wanted, today)
    recent = []
    for a in S.recent(subject_id, today):
        text = (
            (f" {a['start']}" if a.get("start") else "") + ": " + _("strength %(s)s") % {"s": shown(a["strength"], 0)}
        )
        if a.get("hours"):
            text += ", " + minutes_text(float(a["hours"]) * 60)
        if a.get("kind_label"):
            text += f", {a['kind_label']}"
        if a.get("symptom_labels"):
            text += " · " + ", ".join(str(x) for x in a["symptom_labels"])
        if a.get("med_label"):
            text += f" · {a['med_label']}" + (f" ({a['effect_label']})" if a.get("effect_label") else "")
        recent.append({"day": formats.date_format(a["day"], "D d.m."), "text": text})
    hints = []
    for h in S.hints(subject_id, today):
        found = HINTS.get((h["key"], bool(h.get("higher")))) or HINTS.get((h["key"], None))
        if found:
            hints.append(str(found))
    return {
        "day": day,
        "today": today,
        "day_title": "" if day == today else formats.date_format(day, "SHORT_DATE_FORMAT"),
        "attacks": [_attack_text(a) for a in S.day_entry(subject_id, day)],
        "free": S.is_free(subject_id, day),
        "kinds": [{"key": k, "label": str(v)} for k, v in KINDS.items()],
        "symptoms": [{"key": k, "label": str(v)} for k, v in SYMPTOMS.items()],
        "effects": [{"key": str(k), "label": str(v)} for k, v in EFFECTS.items()],
        "meds": [
            {"key": str(m.uid), "label": label(m)}
            for m in Medication.objects.filter(subject_id=subject_id, as_needed=True, end__isnull=True)
        ],
        "months": [
            {
                "month": formats.date_format(m["month"], "F Y"),
                "attacks": m["attacks"],
                "days": m["days"],
                "acute_days": m["acute_days"],
                "strength": "–" if m["strength"] is None else str(m["strength"]),
            }
            for m in S.months(subject_id, today)
        ],
        "recent": recent,
        "hints": hints,
    }


_PAGE = spa.shell("headache", gettext_lazy("Headache diary"))


@login_required
def index(request):
    """The headache diary is a page of the app (ADR-0162); a form posted here acts the same way."""
    ensure_subject(request.user.subject_id)
    if request.method != "POST":
        return _PAGE(request)
    day = act(request, request.POST)
    return redirect(f"{request.path}?d={day.isoformat()}")


index.spa_frame = "headache"  # type: ignore[attr-defined]  # an address of the app (core.spa.routes)
