"""Glucose next to sleep, training and meals (Zielgruppen Z11, ADR-0133)."""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from core import spa
from core.rls import ensure_subject

from . import service as S


def save_target(request, post) -> None:
    """The person's own target range in mg/dL, as set by them or their diabetes team; kindly suggests none."""
    from core.numbers import parse_decimal

    low, high = parse_decimal(post.get("low") or ""), parse_decimal(post.get("high") or "")
    if low is not None and high is not None and 40 <= low < high <= 400:
        S.save_target(request.user.subject_id, low, high)
        messages.success(request, _("Saved."))
    else:
        messages.error(request, _("Please give a range between 40 and 400 mg/dL, the lower value first."))


def course(user) -> dict:
    """The glucose of the last two weeks next to sleep, training and meals, for the API. A display of the
    person's own values: no advice, no warnings, no forecasts (ADR-0133)."""
    from django.utils import formats

    from core.numbers import shown
    from health.models import Concept
    from health.views import fmt

    found = S.course(user.subject_id, timezone.localdate())
    sleep = Concept.objects.filter(code=S.SLEEP).first()
    target = found["target"]
    return {
        "rows": [
            {
                "day": formats.date_format(r["day"], "D d.m."),
                "mean": "–" if r["mean"] is None else f"{r['mean']} mg/dL",
                "range": "–" if r["low"] is None else f"{shown(r['low'], 0)}–{shown(r['high'], 0)}",
                "inside": "–" if r["inside"] is None else f"{r['inside']} %",
                "sleep": "–" if r["sleep"] is None or sleep is None else fmt(float(r["sleep"]), sleep),
                "training": "–" if r["training"] is None else f"{shown(r['training'], 0)} min",
                "energy": "–" if r["energy"] is None else f"{shown(r['energy'], 0)} kcal",
            }
            for r in found["rows"]
        ],
        "low": "" if not target else str(round(target[0])),
        "high": "" if not target else str(round(target[1])),
        "shown": [k for k, on in found["shown"].items() if on],
    }


_PAGE = spa.shell("glucose", gettext_lazy("Glucose course"))


@login_required
def index(request):
    """The glucose course is a page of the app (ADR-0162); a form posted here saves the range the same way."""
    from core.modules import active

    if "glucose" not in active(request.user):
        raise Http404
    ensure_subject(request.user.subject_id)
    if request.method != "POST":
        return _PAGE(request)
    save_target(request, request.POST)
    return redirect("glucose:index")


index.spa_frame = "glucose"  # type: ignore[attr-defined]  # an address of the app (core.spa.routes)
