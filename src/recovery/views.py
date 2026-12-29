"""Recovery together with a counselling service (Zielgruppen Z10, ADR-0132)."""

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

SECTIONS = (
    ("signs", gettext_lazy("My warning signs")),
    ("situations", gettext_lazy("Situations that are risky for me")),
    ("helps", gettext_lazy("What helps me instead")),
    ("people", gettext_lazy("Whom I can call")),
    ("after", gettext_lazy("If it happened: my first steps")),
)
CRAVING = ((0, gettext_lazy("none")), (1, "1"), (2, "2"), (3, "3"), (4, "4"), (5, gettext_lazy("very strong")))


def _on(request):
    from core.modules import active

    if "recovery" not in active(request.user):
        raise Http404


def note(request, post) -> None:
    """Today's entry: "used" (0 or 1) and/or "craving" (0 none to 5 very strong, a moment of the diary)."""
    subject_id = request.user.subject_id
    if post.get("used") in ("0", "1"):
        S.save_used(subject_id, timezone.localdate(), post["used"] == "1")
    if post.get("craving", "") in {str(v) for v, _l in CRAVING}:
        from mind import diary
        from mind.topics import MOMENT

        # a moment of its own: a day's entry would replace the person's evening review
        diary.save(
            subject_id,
            kind=MOMENT,
            moment=timezone.localtime().replace(second=0, microsecond=0, tzinfo=None),
            ratings={"tension.urge_substance": int(post["craving"])},
            texts={},
        )
    messages.success(request, _("Noted."))


def save_plan(request, post) -> None:
    S.save_plan(request.user.subject_id, post)
    messages.success(request, _("Your plan has been saved."))


def overview(user) -> dict:
    """The recovery plan for the API (Zielgruppen Z10): today's choices and the last two weeks, described as
    they were. No forecast, no rating."""
    from django.utils import formats

    from core.numbers import shown

    rows = []
    for r in S.course(user.subject_id, timezone.localdate()):
        said = "–" if r["used"] is None else (_("used") if r["used"] else _("not used"))
        if r["craving"] is not None:
            said += " · " + _("craving") + " " + shown(r["craving"], 0)
        rows.append({"day": formats.date_format(r["day"], "D d.m."), "text": said})
    return {
        "cravings": [{"value": value, "label": str(label)} for value, label in CRAVING],
        "has_plan": bool(S.plan(user.subject_id)),
        "course": rows,
    }


def plan_sections(user) -> list[dict]:
    found = S.plan(user.subject_id)
    return [{"key": k, "label": str(label), "value": found.get(k, "")} for k, label in SECTIONS]


_PAGE = spa.shell("recovery", gettext_lazy("Recovery plan"))


@login_required
def index(request):
    """The recovery plan is a page of the app (ADR-0162); a form posted here notes the same way."""
    _on(request)
    ensure_subject(request.user.subject_id)
    if request.method != "POST":
        return _PAGE(request)
    note(request, request.POST)
    return redirect("recovery:index")


@login_required
def plan_page(request):
    _on(request)
    ensure_subject(request.user.subject_id)
    if request.method != "POST":
        return _PAGE(request)
    save_plan(request, request.POST)
    return redirect("recovery:plan")


index.spa_frame = "recovery"  # type: ignore[attr-defined]  # addresses of the app (core.spa.routes)
plan_page.spa_frame = "recovery"  # type: ignore[attr-defined]
