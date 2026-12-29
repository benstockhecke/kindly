"""Stress and mindfulness (ADR-0066): my stress, the exercises, one exercise."""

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

from . import calm as C
from .topics import CONTEXT, STRESS

MINUTES = (1, 2, 3, 5, 8, 10, 15, 20)
# Usual sources of stress, from the diary's "what was going on".
SOURCES = ("work", "deadlines", "family", "partner", "friends", "money", "ill", "care", "conflict", "screens")


def _level(value):
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number if 0 <= number <= 10 else None


def stress_data(user) -> dict:
    """ "My stress" for the API: the check-in (the slider and where it comes from), the short exercises, and the
    last four weeks in the product's words: as felt, as the watch measures it, where it came from, what helps."""
    from django.urls import reverse
    from django.utils.translation import ngettext

    from core.modules import active
    from goals.presets import for_module

    from .anchors import describe

    subject_id = user.subject_id
    on = active(user)
    o = C.overview(subject_id, timezone.localdate())
    question = STRESS.questions[0]
    exercises = list(C.EXERCISES.values())[:3] if "mindfulness" in on else []
    felt = body = ""
    if o["felt"] is not None:
        felt = _("Felt stress: %(v)s of 100 on average (%(n)s days)") % {"v": o["felt"], "n": o["felt_days"]}
        if o["felt_before"] is not None:
            felt += "; " + _("four weeks before: %(v)s") % {"v": o["felt_before"]}
    if o["body"] is not None:
        body = _("Stress measured by the watch: %(v)s of 100 on average (%(n)s days)") % {
            "v": o["body"],
            "n": o["body_days"],
        }
    helps = []
    for h in o["helps"] if exercises else []:
        if h["calmer"] is not None:
            said = _("afterwards %(v)s points calmer on average (of 10, %(n)s times rated)") % {
                "v": h["calmer"],
                "n": h["rated"],
            }
        else:
            said = ngettext("done once", "done %(n)s times", h["count"]) % {"n": h["count"]}
        helps.append({"key": h["exercise"].key, "title": str(h["exercise"].title), "text": said})
    return {
        "scale": {
            "key": question.key,
            "text": str(question.text),
            "low": str(question.low),
            "high": str(question.high),
            "examples": describe(question.key)["examples"],
            "value": None,
        },
        "sources": [{"key": k, "label": str(CONTEXT[k])} for k in SOURCES],
        "exercises": [_exercise_card(e) for e in exercises],
        "empty": not o["felt"] and not o["body"] and not o["helps"],
        "felt": felt,
        "body": body,
        "high": [
            {"label": str(x["label"]), "count": ngettext("%(n)s time", "%(n)s times", x["count"]) % {"n": x["count"]}}
            for x in o["sources"]
        ],
        "high_note": ngettext(
            "From %(n)s of %(all)s entries with high stress.",
            "From %(n)s of %(all)s entries with high stress.",
            o["high_entries"],
        )
        % {"n": o["high_entries"], "all": o["entries"]}
        if o["sources"]
        else "",
        "helps": helps,
        "presets": [
            {
                "key": p.key,
                "label": str(p.title),
                "href": f"{reverse('goals:experiments')}?preset={p.key}#new-experiment",
            }
            for p in (for_module(on, "stress") if "goals" in on else [])
        ],
    }


def _exercise_card(e) -> dict:
    from django.utils.translation import ngettext

    return {
        "key": e.key,
        "title": str(e.title),
        "minutes": e.minutes,
        "length": ngettext("%(n)s minute", "%(n)s minutes", e.minutes) % {"n": e.minutes},
        "summary": str(e.summary),
    }


def exercises_data() -> list[dict]:
    return [_exercise_card(e) for e in C.EXERCISES.values()]


def exercise_data(key: str) -> dict | None:
    """One exercise with its steps; None when there is none of that name."""
    e = C.EXERCISES.get(key)
    if e is None:
        return None
    return {
        **_exercise_card(e),
        "steps": [str(step) for step in e.steps],
        "origin": str(e.origin),
        "breath": e.breath,
        "choices": list(MINUTES),
    }


def save_practice(request, key: str, post) -> bool:
    """Notes that an exercise was done (minutes, and how tense before and after, 0 to 10, both optional); False
    when there is no such exercise."""
    found = C.EXERCISES.get(key)
    if found is None:
        return False
    try:
        minutes = max(1, min(60, int(post.get("minutes") or found.minutes)))
    except ValueError:
        minutes = found.minutes
    C.save_practice(request.user.subject_id, key, minutes, _level(post.get("before")), _level(post.get("after")))
    messages.success(request, _("Noted. Well done for taking the time."))
    return True


_STRESS = spa.shell("stress", gettext_lazy("My stress"))


@login_required
def stress(request):
    """ "My stress" is a page of the app (ADR-0162)."""
    ensure_subject(request.user.subject_id)
    return _STRESS(request)


@login_required
def calm(request):
    ensure_subject(request.user.subject_id)
    return _STRESS(request)


@login_required
def exercise(request, key):
    if key not in C.EXERCISES:
        raise Http404
    ensure_subject(request.user.subject_id)
    if request.method != "POST":
        return _STRESS(request, key)
    save_practice(request, key, request.POST)
    return redirect("mind:stress")


for _view in (stress, calm, exercise):
    _view.spa_frame = "stress"  # type: ignore[attr-defined]  # addresses of the app (core.spa.routes)
