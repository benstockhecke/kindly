"""Dividing one's energy (Zielgruppen Z7, ADR-0129): few entries a day, large targets, nothing required."""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from core import spa
from core.rls import ensure_subject

from . import service as S

# One tap: the diary's energy (0-100) in five large steps.
LEVELS = (
    (0, gettext_lazy("very little")),
    (25, gettext_lazy("little")),
    (50, gettext_lazy("some")),
    (75, gettext_lazy("quite a lot")),
    (100, gettext_lazy("plenty")),
)


def act(request, post) -> None:
    """One tap ("energy": one of the five steps) goes into the diary as a moment; "limit" saves the person's own
    heart rate limit (kindly suggests none). What there is to say goes to the messages."""
    if post.get("action") == "limit":
        try:
            value = int(post.get("limit") or 0)
        except ValueError:
            value = 0
        if 60 <= value <= 200:
            S.save_limit(request, value)
            messages.success(request, _("Saved."))
        else:
            messages.error(request, _("Please give a heart rate between 60 and 200."))
        return
    try:
        level = int(post.get("energy", ""))
    except ValueError:
        level = -1
    if level in dict(LEVELS):
        from mind import diary
        from mind.topics import MOMENT

        diary.save(
            request.user.subject_id,
            kind=MOMENT,
            moment=timezone.localtime().replace(second=0, microsecond=0, tzinfo=None),
            ratings={"general.energy": level},
            texts={},
        )
        messages.success(request, _("Noted."))


def pacing(user) -> dict:
    """ "Energy and strain" for the API (Zielgruppen Z7): the five steps to tap, the last two weeks, the days after
    big strain described as they were, and the person's own heart rate limit."""
    from django.utils import formats

    from core.numbers import shown

    subject_id = user.subject_id
    today = timezone.localdate()
    course = S.course(subject_id, today)

    def number(value) -> str:
        return "–" if value is None else shown(value, 0)

    return {
        "levels": [{"value": value, "label": str(label)} for value, label in LEVELS],
        "hint": bool(S.hint(subject_id, today)),
        "limit": course["limit"],
        "rows": [
            {
                "day": formats.date_format(r["day"], "D d.m."),
                "steps": number(r["steps"]),
                "above": "–" if r["above"] is None else str(r["above"]),
                "energy": number(r["energy"]),
                "mood": number(r["mood"]),
            }
            for r in course["rows"]
        ],
        "after": [
            _("After %(day)s (%(steps)s steps):")
            % {"day": formats.date_format(a["day"], "D d.m."), "steps": shown(a["steps"], 0)}
            + f" {_('energy the day after')} {number(a['next1'])}, {_('two days after')} {number(a['next2'])} ("
            + _("usually %(u)s") % {"u": shown(a["usual"], 0)}
            + ")"
            for a in course.get("after") or []
        ],
    }


_PAGE = spa.shell("energy", gettext_lazy("Energy and strain"))


@login_required
def index(request):
    """ "Energy and strain" is a page of the app (ADR-0162); a form posted here acts the same way."""
    ensure_subject(request.user.subject_id)
    if request.method != "POST":
        return _PAGE(request)
    act(request, request.POST)
    return redirect("energy:index")


index.spa_frame = "energy"  # type: ignore[attr-defined]  # an address of the app (core.spa.routes)
