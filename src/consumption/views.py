"""Drinks (Zielgruppen Z2, ADR-0124)."""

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
from .mappers import GLASSES, MAX_GLASSES


def _day(value, today: date) -> date:
    try:
        day = date.fromisoformat(value or "")
    except ValueError:
        return today
    return min(max(day, today - timedelta(days=60)), today)


def save_drinks(request, post) -> date:
    """The drinks of a day in standard glasses, from the form's fields (one count per kind of glass), or
    "nothing on this day" (action "none"); the day. One entry per day: saving again replaces it."""
    day = _day(post.get("day"), timezone.localdate())
    counts = {}
    for key in GLASSES:
        try:
            counts[key] = max(0, min(MAX_GLASSES, int(post.get(key) or 0)))
        except ValueError:
            counts[key] = 0
    S.save_entry(request.user.subject_id, day, counts, none=post.get("action") == "none")
    messages.success(request, _("Saved."))
    return day


def _experiment(key: str) -> dict | None:
    from django.urls import reverse

    from goals.presets import PRESETS

    found = PRESETS.get(key)
    if found is None:
        return None
    return {
        "text": f"{found.title}: {found.change}",
        "href": f"{reverse('goals:experiments')}?preset={key}#new-experiment",
    }


def drinks(user, wanted: str = "") -> dict:
    """The drinks diary for the API (Zielgruppen Z2): the glasses of the chosen day, the last weeks, and the
    evenings with the nights after. Calm and without moral: no rating, no streak, no counter."""
    from django.utils import formats

    from core.numbers import shown
    from health.models import Concept
    from health.views import fmt

    subject_id = user.subject_id
    today = timezone.localdate()
    day = _day(wanted, today)
    current = S.entry(subject_id, day)
    course = S.course(subject_id, today)
    sleep = Concept.objects.filter(code=S.SLEEP).first()

    def short(d) -> str:
        return formats.date_format(d, "d.m.")

    return {
        "day": day,
        "today": today,
        "title": "" if day == today else formats.date_format(day, "l, j. F"),
        "previous": day - timedelta(days=1),
        "next": day + timedelta(days=1) if day < today else None,
        "glasses": [
            {"key": k, "name": str(name), "size": str(size), "count": current.get(k, 0)}
            for k, (name, size, _g) in GLASSES.items()
        ],
        "none": bool(current.get("none")),
        "weeks": [
            {
                "span": f"{short(w['first'])}–{short(w['last'])}",
                "text": "" if w["grams"] is None else _("%(g)s g of alcohol") % {"g": w["grams"]},
            }
            for w in course["weeks"]
        ],
        "rows": [
            {
                "day": formats.date_format(r["day"], "D d.m."),
                "grams": "–" if r["grams"] is None else f"{shown(r['grams'], 0)} g",
                "fddb": bool(r["from_fddb"]) and r["grams"] is not None,
                "sleep": "–" if r["sleep"] is None or sleep is None else fmt(float(r["sleep"]), sleep),
                "hrv": "–" if r["hrv"] is None else f"{shown(r['hrv'], 0)} ms",
                "resting": "–" if r["resting"] is None else f"{shown(r['resting'], 0)} /min",
            }
            for r in course["rows"]
        ],
        "experiment": _experiment("four_weeks_dry"),
        "heavy": bool(course.get("heavy")),
    }


def save_smoking(request, post) -> None:
    """The stop date (action "stop", "day"), or today's craving (0 to 10) and cigarettes (optional)."""
    from . import smoking

    subject_id = request.user.subject_id
    day = _day(post.get("day"), timezone.localdate())
    if post.get("action") == "stop":
        smoking.save_entry(subject_id, day, stop=True)
    else:

        def count(name, high):
            try:
                value = int(post.get(name) or "")
            except ValueError:
                return None
            return value if 0 <= value <= high else None

        smoking.save_entry(subject_id, day, craving=count("craving", 10), cigarettes=count("cigarettes", 100))
    messages.success(request, _("Saved."))


def smoke_free(user) -> dict:
    """ "Smoke-free" for the API (Zielgruppen Z8): the stop date, how the person's values developed since (means
    since the stop and in the four weeks before), the cravings of the last two weeks. No counter, no pressure."""
    from django.utils import formats

    from core.numbers import shown
    from health.models import Concept
    from health.views import fmt

    from . import smoking

    today = timezone.localdate()
    found = smoking.since_stop(user.subject_id, today)
    sleep = Concept.objects.filter(code=smoking.SLEEP).first()
    values = []
    for v in found["values"]:
        if v["code"] == "loinc:40443-4":
            said = (
                _("Resting heart rate")
                + ": "
                + _("%(s)s/min since, %(b)s/min in the four weeks before")
                % {
                    "s": shown(v["since"], 0),
                    "b": shown(v["before"], 0),
                }
            )
        elif v["code"] == "kindly:hrv.night_rmssd":
            said = (
                _("Night HRV")
                + ": "
                + _("%(s)s ms since, %(b)s ms in the four weeks before")
                % {
                    "s": shown(v["since"], 0),
                    "b": shown(v["before"], 0),
                }
            )
        elif sleep is not None:
            said = _("Sleep") + f": {fmt(float(v['since']), sleep)} / {fmt(float(v['before']), sleep)}"
        else:
            continue
        values.append(said)
    return {
        "today": today,
        "stop": formats.date_format(found["stop"], "SHORT_DATE_FORMAT") if found["stop"] else "",
        "values": values,
        "cravings": " · ".join(
            f"{formats.date_format(d, 'd.m.')} {shown(v, 0)}" for d, v in sorted(found["cravings"].items())
        ),
        "experiment": _experiment("smokefree"),
    }


_DRINKS = spa.shell("alcohol", gettext_lazy("Drinks"))
_SMOKEFREE = spa.shell("smokefree", gettext_lazy("Smoke-free"))


@login_required
def alcohol(request):
    """The drinks diary is a page of the app (ADR-0162); a form posted here saves the same way."""
    ensure_subject(request.user.subject_id)
    if request.method != "POST":
        return _DRINKS(request)
    day = save_drinks(request, request.POST)
    return redirect(f"{request.path}?d={day.isoformat()}")


@login_required
def smokefree(request):
    """Smoke-free (Zielgruppen Z8, ADR-0130): a page of the app; a form posted here saves the same way."""
    ensure_subject(request.user.subject_id)
    if request.method != "POST":
        return _SMOKEFREE(request)
    save_smoking(request, request.POST)
    return redirect("consumption:smokefree")


alcohol.spa_frame = "alcohol"  # type: ignore[attr-defined]  # addresses of the app (core.spa.routes)
smokefree.spa_frame = "smokefree"  # type: ignore[attr-defined]
