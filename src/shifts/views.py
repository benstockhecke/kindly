"""Shift work (Zielgruppen Z9, ADR-0131)."""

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
from .mappers import SHIFTS

SHOWN_DAYS = 21


def _span(today: date) -> tuple[date, date]:
    first = today - timedelta(days=today.weekday())  # this week's Monday
    return first, first + timedelta(days=SHOWN_DAYS - 1)


def act(request, post) -> None:
    """Saves the shifts of the three weeks shown ("d-<day>": the kind of shift, "" for none), or fills in a
    rotation ("rotation": "pattern" like FFSSNN--, "start", "weeks"). For the page's forms and the API."""
    subject_id = request.user.subject_id
    today = timezone.localdate()
    first, _last = _span(today)
    if post.get("action") == "rotation":
        try:
            start = date.fromisoformat(post.get("start") or "")
            weeks = int(post.get("weeks") or 4)
        except ValueError:
            start, weeks = today, 4
        if S.rotation(subject_id, start, post.get("pattern") or "", weeks * 7):
            messages.success(request, _("Saved."))
        else:
            messages.error(request, _("Please write the rotation with F, S, N and - (e.g. FFSSNN--)."))
        return
    for i in range(SHOWN_DAYS):
        day = first + timedelta(days=i)
        value = post.get(f"d-{day.isoformat()}")
        if value is not None:
            S.set_shift(subject_id, day, value)
    messages.success(request, _("Saved."))


def plan(user) -> dict:
    """The shift plan for the API (Zielgruppen Z9): three weeks from this Monday, a shift per day (the person's
    own, else what their calendar says), and sleep and daylight per kind of shift."""
    from django.utils import formats

    from core.numbers import shown
    from health.models import Concept
    from health.views import fmt

    subject_id = user.subject_id
    today = timezone.localdate()
    first, last = _span(today)
    own, calendar = S.plan(subject_id, first, last), S.from_calendar(subject_id, first, last)
    sleep = Concept.objects.filter(code=S.SLEEP).first()
    days = []
    for i in range(SHOWN_DAYS):
        day = first + timedelta(days=i)
        found = calendar.get(day) if day not in own else None
        days.append(
            {
                "day": day,
                "label": formats.date_format(day, "D d.m."),
                "today": day == today,
                "shift": own.get(day, "") or found or "",
                "calendar": bool(found),
            }
        )
    return {
        "days": days,
        "shifts": [{"key": k, "label": str(label)} for k, (_n, label) in SHIFTS.items()],
        "today": today,
        "per_shift": [
            {
                "label": str(r["label"]),
                "days": r["days"],
                "sleep": "–" if r["sleep"] is None or sleep is None else fmt(float(r["sleep"]), sleep),
                "sunshine": "–" if r["sunshine"] is None else f"{shown(r['sunshine'], 1)} h",
            }
            for r in S.per_shift(subject_id, today)
        ],
    }


_PAGE = spa.shell("shifts", gettext_lazy("Shift plan"))


@login_required
def index(request):
    """The shift plan is a page of the app (ADR-0162); a form posted here acts the same way."""
    ensure_subject(request.user.subject_id)
    if request.method != "POST":
        return _PAGE(request)
    act(request, request.POST)
    return redirect("shifts:index")


index.spa_frame = "shifts"  # type: ignore[attr-defined]  # an address of the app (core.spa.routes)
