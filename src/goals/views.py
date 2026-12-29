"""Goals and self-experiments (ADR-0055)."""

from __future__ import annotations

from datetime import date, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import redirect
from django.utils import formats, timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from core import notes, spa
from core.rls import ensure_subject
from health.models import Concept, Observation

from . import service as S
from .models import Experiment, Goal

# Values most people look at first; offered as quick choices when there is data.
COMMON = (
    "loinc:93832-4",
    "loinc:40443-4",
    "kindly:hrv.night_rmssd",
    "loinc:41950-7",
    "kindly:mind.mood",
    "kindly:mind.tension",
    "kindly:mind.energy",
    "kindly:body.pain",
    "loinc:29463-7",
    "kindly:sleep.score",
    "kindly:cpap.ahi",
    "kindly:stress.avg",
    "kindly:women.hot_flushes",
    "kindly:women.night_sweats",
    "kindly:mind.stress_day",
    "kindly:mind.stress",
)
MAX_COMMON = 8
RECENT_DAYS = 120  # only values the person has recorded lately: an experiment needs them


def _concepts(subject_id) -> list:
    since = timezone.localdate() - timedelta(days=RECENT_DAYS)
    codes = (
        Observation.objects.filter(subject_id=subject_id, day__gte=since)
        .values_list("concept_id", flat=True)
        .distinct()
    )
    return sorted(Concept.objects.filter(code__in=list(codes), kind="quantity"), key=lambda c: str(c.name).lower())


def _choices(concepts) -> dict:
    """Quick choices and the rest grouped by area (request, 2026-12-04: one long
    list of all values is not usable)."""
    from health.domains import DOMAINS, SHORT

    by_code = {c.code: c for c in concepts}
    common = [by_code[code] for code in COMMON if code in by_code][:MAX_COMMON]
    for c in common:  # on a chip without the explanation in brackets; the full name as a tooltip
        c.short = str(c.name).split(" (")[0]
    groups: dict = {}
    for c in concepts:
        area = next((d for d in (c.domains or []) if d in DOMAINS), "")
        groups.setdefault(area, []).append(c)
    ordered = [(SHORT.get(a, _("Other")), groups[a]) for a in [*DOMAINS, ""] if a in groups]
    return {"common": common, "groups": ordered}


def _number(value, whole=False):
    from core.numbers import parse_decimal

    return parse_decimal(value, whole=whole)  # raises Ambiguous for "1.234" (I18N-02)


def _date(value):
    try:
        return date.fromisoformat(value) if value else None
    except ValueError:
        return None


def ref(experiment) -> str:
    return f"exp-{experiment.uid}"


def text(experiment) -> dict:
    try:
        return notes.decrypt(experiment.box, subject_id=experiment.subject_id, ref=ref(experiment))
    except Exception:  # noqa: BLE001
        return {"title": "–", "change": "", "note": ""}


def save_goal(request, subject_id, post) -> None:
    from core.numbers import Ambiguous

    code = post.get("concept")
    concept = Concept.objects.filter(code=code).first()
    try:
        target = _number(post.get("target"), whole=concept is not None and concept.decimals == 0)
    except Ambiguous:
        messages.error(
            request,
            _(
                "Is that a number with thousands or with decimals? Please write it without a "
                "thousands separator, e.g. 1234 or 1,5."
            ),
        )
        return
    if concept is None or target is None or not concept.plausible(target):
        messages.error(request, _("Please choose a value and a plausible target."))
        return
    today = timezone.localdate()
    Goal.objects.update_or_create(
        subject_id=subject_id,
        concept=code,
        defaults={
            "target": target,
            "by_date": _date(post.get("by_date")),
            "start_value": S.current(subject_id, code, today),
        },
    )
    messages.success(request, _("Your goal is set."))


def _back(request, default: str):
    next_url = request.POST.get("next")
    return redirect(next_url if next_url and next_url.startswith("/") and not next_url.startswith("//") else default)


def act_goal(request, post) -> bool:
    """What the goals page can do, from ``post``: "goal" sets a target for a value, "goal_delete" removes one by
    its id. False for anything else. What there is to say goes to the messages. For the form and the API."""
    subject_id = request.user.subject_id
    action = post.get("action")
    if action == "goal":
        save_goal(request, subject_id, post)
    elif action == "goal_delete":
        Goal.objects.filter(subject_id=subject_id, pk=post.get("id") or None).delete()
    else:
        return False
    return True


def act_experiment(request, post) -> bool:
    """What the page of self-experiments can do, from ``post``: "experiment" sets one up (title, change, up to four
    "outcome" values, start, days), "experiment_delete" removes one by its uid. For the form and the API."""
    subject_id = request.user.subject_id
    action = post.get("action")
    if action == "experiment":
        title = (post.get("title") or "").strip()[:200]
        chosen = list(dict.fromkeys(c for c in post.getlist("outcome") if c))
        outcomes = [c for c in chosen if Concept.objects.filter(code=c).exists()]
        try:
            days = max(7, min(90, int(post.get("days") or 14)))
        except ValueError:
            days = 14
        if not title or not outcomes:
            messages.error(request, _("Please say what you try and choose at least one value to watch."))
        elif len(outcomes) > 4:
            messages.error(
                request,
                _("Please choose at most four values: with more, a difference appears by chance too easily."),
            )
        else:
            experiment = Experiment(
                subject_id=subject_id,
                outcomes=outcomes,
                days=days,
                baseline_days=days,
                start=_date(post.get("start")) or timezone.localdate(),
            )
            experiment.box = notes.encrypt(
                {"title": title, "change": (post.get("change") or "")[:1000], "note": ""},
                subject_id=subject_id,
                ref=ref(experiment),
            )
            experiment.save()
            messages.success(request, _("Your self-experiment is set up."))
    elif action == "experiment_delete":
        try:
            Experiment.objects.filter(subject_id=subject_id, uid=post.get("uid")).delete()
        except (ValueError, ValidationError):  # not a uid
            return False
    else:
        return False
    return True


def _short(day) -> str:
    return formats.date_format(day, "SHORT_DATE_FORMAT")


def _tried(subject_id, today, results: bool) -> list[dict]:
    """The person's self-experiments, newest first, as the pages show them: when they run in the product's words,
    the values watched, and (``results``) what the comparison says so far."""
    from core.numbers import shown

    verdicts = {
        "clear": _("clearly different"),
        "maybe": _("perhaps different; more days would tell"),
        "none": _("no clear difference"),
        "few": _("too few days with a value yet (at least 5 in each phase)"),
    }
    found = []
    for e in Experiment.objects.filter(subject_id=subject_id).order_by("-start"):
        end = e.start + timedelta(days=e.days - 1)
        running, upcoming = e.start <= today <= end, e.start > today
        when = f"{_short(e.start)}–{_short(end)}"
        if running:
            when += " · " + _("day %(n)s of %(m)s") % {"n": (today - e.start).days + 1, "m": e.days}
        elif upcoming:
            when += " · " + _("not started yet")
        names = {c.code: str(c.name).split(" (")[0] for c in Concept.objects.filter(code__in=e.outcomes)}
        row = {
            "uid": str(e.uid),
            **{k: v for k, v in text(e).items() if k in ("title", "change")},
            "when": when,
            "running": running,
            "upcoming": upcoming,
            "watched": [names.get(c, c) for c in e.outcomes],
            "results": [],
        }
        if results and not upcoming:
            for r in S.experiment_result(e, today):
                measured = r["result"] or {}
                row["results"].append(
                    {
                        "name": str(r["concept"].name),
                        "measured": bool(r["result"]),
                        "before": shown(measured["before"]) if measured else "",
                        "during": shown(measured["during"]) if measured else "",
                        "n_before": measured.get("n_before", 0),
                        "n_during": measured.get("n_during", 0),
                        "verdict": str(verdicts[r["verdict"] if measured else "few"]),
                        "clear": bool(measured) and r["verdict"] == "clear",
                    }
                )
        found.append(row)
    return found


def _choices_shown(choices: dict) -> dict:
    return {
        "common": [{"code": c.code, "name": str(c.name), "short": c.short} for c in choices["common"]],
        "groups": [
            {"label": str(label), "items": [{"code": c.code, "name": str(c.name)} for c in items]}
            for label, items in choices["groups"]
        ],
    }


def _goal_shown(status: dict) -> dict:
    """One goal in the product's words: where it stands and the target, the trend and what the chosen day needs.
    No share of the way, no verdict (ADR-0110, decision 5.4)."""
    from django.urls import reverse

    from core.numbers import shown
    from health.units import shown_unit
    from health.views import fmt

    goal, concept, now = status["goal"], status["concept"], status["now"]
    row = {
        "id": goal.pk,
        "name": str(concept.name) if concept else goal.concept,
        "href": reverse("health:concept", args=[goal.concept]),
        "values": now is not None and concept is not None,
        "summary": "",
        "trend": "",
        "needed": "",
        "warning": "",
    }
    if concept is None:
        return row
    said = {"target": fmt(float(goal.target), concept), "unit": shown_unit(concept.unit, concept.code)}
    if now is None:
        row["summary"] = _("Target %(target)s %(unit)s. No values in the last weeks.") % said
        return row
    row["summary"] = _("So far %(now)s, target %(target)s %(unit)s.") % {**said, "now": fmt(float(now), concept)}
    if goal.by_date:
        row["summary"] += " " + _("By %(date)s.") % {"date": _short(goal.by_date)}
    if status["reached"]:
        return row
    if status.get("per_week") is not None:
        row["trend"] = _("Trend: %(pace)s per week.") % {"pace": shown(status["per_week"], concept.decimals)}
        if status.get("eta"):
            row["trend"] += " " + _("At this pace around %(date)s.") % {
                "date": formats.date_format(status["eta"], "F Y")
            }
    from core import circumstances as C

    # ADR-0179: the pace is not the question then
    expecting = goal.concept == S.WEIGHT and status.get("down") and C.of(goal.subject_id) & {C.PREGNANT, C.POSTPARTUM}
    if expecting:
        row["warning"] = _(
            "Losing weight is no goal for a pregnancy or the weeks after a birth: talk to your doctor or midwife."
        )
    if status.get("needed") is not None:
        row["needed"] = _("By the chosen day that needs %(n)s per week.") % {
            "n": shown(status["needed"], concept.decimals)
        }
        if status.get("too_fast") and not expecting:
            row["warning"] = (
                _("That is faster than the usual advice for weight (at most about 1 %% of the body weight a week).")
                % {}
            )
    return row


def goals_page(user) -> dict:
    """The goals page for the API. Self-experiments are goals too (request, 2026-12-09: listed here, marked, kept
    and evaluated on their own page."""
    subject_id = user.subject_id
    today = timezone.localdate()
    tried = _tried(subject_id, today, results=False)
    return {
        "goals": [_goal_shown(S.goal_status(g, today)) for g in Goal.objects.filter(subject_id=subject_id)],
        "experiments": [x for x in tried if x["running"] or x["upcoming"]],
        "experiments_done": [x for x in tried if not x["running"] and not x["upcoming"]],
        "choices": _choices_shown(_choices(_concepts(subject_id))),
    }


def experiments_page(user, preset_key: str = "") -> dict:
    """The page of self-experiments for the API; ``preset_key`` fills the form with a ready-made one (ADR-0062)."""
    from django.utils.translation import ngettext

    from core import brand
    from core.modules import active

    from .presets import PRESETS, by_goal

    subject_id = user.subject_id
    today = timezone.localdate()
    concepts = _concepts(subject_id)
    choices = _choices(concepts)
    on = active(user)
    preset = PRESETS.get(preset_key or "")
    preset = preset if preset and set(preset.modules) & on else None
    chosen = _preset_choices(preset, concepts, choices, today) if preset else {}
    missing = len(chosen.get("missing", []))
    note = ""
    if missing:
        note = ngettext(
            "There are no entries yet for one of these values. %(brand)s compares with the days before, so the "
            "start is in two weeks: enter it daily until then.",
            "There are no entries yet for %(n)s of these values. %(brand)s compares with the days before, so the "
            "start is in two weeks: enter them daily until then.",
            missing,
        ) % {"n": missing, "brand": brand.name()}
    return {
        "experiments": _tried(subject_id, today, results=True),
        "choices": _choices_shown(choices),
        "preset_goals": [
            {"title": str(g["title"]), "presets": [{"key": p.key, "title": str(p.title)} for p in g["presets"]]}
            for g in by_goal(on)
        ],
        "preset": {"key": preset.key, "title": str(preset.title), "change": str(preset.change), "days": preset.days}
        if preset
        else None,
        "ticked": sorted(chosen.get("ticked", [])),
        "missing": note,
        "start": chosen.get("start", today),
    }


_GOALS = spa.shell("goals", gettext_lazy("Goals"))
_EXPERIMENTS = spa.shell("experiments", gettext_lazy("Self-experiments"))


@login_required
def index(request):
    """Goals: a target for a value (under "Plan", ADR-0119). A page of the app (ADR-0162); a form posted here, as
    pages that have not moved do, acts the same way."""
    ensure_subject(request.user.subject_id)
    if request.method != "POST":
        return _GOALS(request)
    act_goal(request, request.POST)
    return _back(request, "goals:index")


@login_required
def experiments(request):
    """Self-experiments (ADR-0055): a change tried for some days and what it did (under "Insights", ADR-0119).
    A page of the app (ADR-0162)."""
    ensure_subject(request.user.subject_id)
    if request.method != "POST":
        return _EXPERIMENTS(request)
    act_experiment(request, request.POST)
    return _back(request, "goals:experiments")


index.spa_frame = "goals"  # type: ignore[attr-defined]  # addresses of the app (core.spa.routes)
experiments.spa_frame = "experiments"  # type: ignore[attr-defined]


def _preset_choices(preset, concepts, choices, today) -> dict:
    """A ready-made experiment: its values come first and are ticked. Values
    without entries yet are ticked too; then the experiment starts in two
    weeks, so that there are days to compare with (ADR-0062)."""
    recorded = {c.code for c in concepts}
    chosen = list(Concept.objects.filter(code__in=preset.outcomes))
    chosen.sort(key=lambda c: preset.outcomes.index(c.code))
    for c in chosen:
        c.short = str(c.name).split(" (")[0]
    missing = [c for c in chosen if c.code not in recorded]
    choices["common"] = chosen + [c for c in choices["common"] if c.code not in preset.outcomes]
    return {
        "ticked": {c.code for c in chosen},
        "missing": missing,
        "start": today + timedelta(days=14) if missing else today,
    }


def today_lines(subject_id, day):
    """A running self-experiment in "Today" (ADR-0055)."""
    from django.urls import reverse

    lines = []
    for e in Experiment.objects.filter(subject_id=subject_id, start__lte=day):
        if day <= e.start + timedelta(days=e.days - 1):
            lines.append(
                {
                    "title": _("Self-experiment “%(title)s”: day %(n)s of %(m)s")
                    % {"title": text(e)["title"], "n": (day - e.start).days + 1, "m": e.days},
                    "time": "",
                    "url": reverse("goals:experiments"),
                    "due": False,
                }
            )
    return lines
