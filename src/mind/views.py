"""
The diary (ADR-0041, ADR-0042): moments, the look back on the day, the
entries of the last two weeks, the topics with their tools (skills,
breathing, activities, weekly card) and the crisis plan. Personal accounts
only.
"""

from __future__ import annotations

import re
import uuid
from datetime import date, datetime, timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_POST

from core import notes, spa
from core.rls import ensure_subject

from . import activities as acts
from . import diary as entries
from . import settings_store
from .skills import CAUTION, DEFAULT_LIMITS, HIGH, ZONES, experience, named, seal_name, suggestions, zone_of
from .topics import (
    CONTEXT,
    DAY,
    EMOTIONS,
    LEVEL,
    LIFE_AREAS,
    MAXIMUM,
    MOMENT,
    QUESTIONS,
    SCALE,
    TEXT,
    YESNO,
    active,
)
from .week import build as build_week
from .week import monday

LIST_DAYS = 14
EVENING = 18  # from this hour the look back on the day is open
ENTRY_KEY = re.compile(r"(moment-[0-9a-f-]{36}|day-\d{4}-\d{2}-\d{2})")
ACT_KEY = re.compile(r"act-[0-9a-f-]{36}")
CRISIS = [
    ("signs", gettext_lazy("How do I notice that a crisis is beginning? (thoughts, feelings, situations)")),
    ("self", gettext_lazy("What can I do myself to calm down?")),
    ("distract", gettext_lazy("People and places that take my mind off things")),
    ("people", gettext_lazy("Whom can I ask for help? (name, phone)")),
    ("professionals", gettext_lazy("Professionals: therapist, doctor, clinic (name, phone)")),
    ("safe", gettext_lazy("How do I make my surroundings safer?")),
    ("reasons", gettext_lazy("What matters to me and makes life worth living")),
]
HELPED = {"0": 0, "1": 1, "2": 2}


def _help_message() -> str:
    return format_html(
        _(
            "If it gets too much: the Telefonseelsorge is there day and night, free of charge: "
            '<a href="tel:08001110111">0800 111 0 111</a> or <a href="tel:08001110222">0800 111 0 222</a>; in an '
            'emergency <a href="tel:112">112</a>. Your <a href="{url}">crisis plan</a>.'
        ),
        url=reverse("mind:crisis"),
    )


# --- Questions of the person's topics ---------------------------------------------------------------


def _questions(subject_id, when: str, kinds) -> list:
    """The questions of the person's topics; an optional one only when the person's themes ask for it (ADR-0144)."""
    from core.modules import presets_for
    from core.profile import load

    packages = None
    found = []
    for t in active(subject_id):
        chosen = None
        if any(q.optional for q in t.questions):
            if packages is None:
                packages = set(load(subject_id).packages or [])
            chosen = presets_for(packages, t.key, "questions")
        found += [
            q
            for q in t.asked(when)
            if q.kind in kinds and (not q.optional or chosen is None or q.key.split(".", 1)[1] in chosen)
        ]
    return found


def scales(when: str, values: dict | None = None, subject_id=None, only: str | None = None) -> list[dict]:
    """The sliders of the person's topics, with a value only if one was given;
    with examples per step and the colour scheme (mind/anchors.py); the
    tension zones are the person's own DBT limits."""
    from .anchors import describe

    values = values or {}
    limits = DEFAULT_LIMITS
    if subject_id is not None:
        limits = {**DEFAULT_LIMITS, **(settings_store.get(subject_id).zones or {})}
    return [
        {"q": q, "value": values.get(q.key), "meta": describe(q.key), "limits": limits}
        for q in _questions(subject_id, when, {SCALE})
        if only is None or q.key == only
    ]


def _ratings(post, subject_id, when: str) -> dict:
    """Sliders count only when touched (a slider has no "empty"); levels
    and yes/no only when chosen."""
    found = {}
    for q in _questions(subject_id, when, {SCALE, LEVEL, YESNO}):
        if q.kind == SCALE and post.get(f"{q.key}_set") != "1":
            continue
        try:
            value = int(post.get(q.key))
        except (TypeError, ValueError):
            continue
        if 0 <= value <= MAXIMUM[q.kind]:
            found[q.key] = value
    return found


def _skills_context(subject_id) -> dict:
    stored = settings_store.get(subject_id)
    mine = sorted(named(stored.skills, subject_id), key=lambda s: not s["kit"])  # the kit first
    return {
        "by_zone": [(ZONES[z], [s for s in mine if s["zone"] == z]) for z in (HIGH, "mid", "low")],
        "keys": {s["key"] for s in mine},
        "names": {s["key"]: s["name"] for s in mine},
        "limits": {**DEFAULT_LIMITS, **(stored.zones or {})},
    }


def _after_saving(request, subject_id, ratings: dict, skills_ctx: dict | None) -> None:
    """A calm pointer, never a block: own skills at high tension, help after
    strong urges. Nothing is sent anywhere, nobody is alerted."""
    tension = ratings.get("tension.tension")
    if tension is not None and skills_ctx:
        if zone_of(tension, skills_ctx["limits"]) == HIGH:
            high = [s for z, items in skills_ctx["by_zone"] for s in items if s["zone"] == HIGH]
            names = [s["name"] for s in high if s["kit"]] or [s["name"] for s in high]
            if names:
                messages.info(
                    request,
                    _("Your skills for high tension: %(skills)s.") % {"skills": ", ".join(str(n) for n in names)},
                )
    if ratings.get("stress.now", 0) >= 70:  # a calm pointer to the exercises (ADR-0066)
        messages.info(request, _("Under “Stress” you find short exercises, e.g. the three-minute breathing space."))
    if (
        ratings.get("tension.urge_selfharm", 0) >= 4
        or ratings.get("tension.urge_suicide", 0) >= 3
        or ratings.get("tension.selfharm") == 1
    ):
        if settings.KINDLY_CRISIS_HINTS:
            messages.warning(request, _help_message())


# --- Diary ------------------------------------------------------------------------------------------


def _present(entries_, subject_id) -> list:
    """Readable entries: labels for answers, feelings, context and skills;
    urges only when not zero (a row of zeros says nothing and weighs on the
    page), with "no urges" said once instead."""
    emotion_names = {k: v for _g, words in EMOTIONS.values() for k, v in words.items()}
    names = _skills_context(subject_id)["names"] if any(e["skills"] for e in entries_) else {}
    for entry in entries_:
        shown, quiet = [], False
        for a in entry["answers"]:
            question = QUESTIONS.get(a.get("q"))
            if question is not None and question.sensitive and not a.get("value"):
                quiet = True
                continue
            shown.append(
                {
                    "label": question.label if question else a.get("text"),
                    "value": _shown(a),
                    "sensitive": bool(question and question.sensitive),
                }
            )
        entry["ratings"] = shown
        entry["no_urges"] = quiet and not any(r["sensitive"] for r in shown)
        entry["emotion_labels"] = [emotion_names[e] for e in entry["emotions"] if e in emotion_names]
        entry["context_labels"] = [CONTEXT[c] for c in entry["context"] if c in CONTEXT]
        entry["skill_labels"] = [names.get(s_, s_) for s_ in entry["skills"]]
        if entry["note"] and not entry["note"].get("unreadable"):
            entry["note_answers"] = [
                {
                    "label": QUESTIONS[a["q"]].label if a.get("q") in QUESTIONS else a.get("text"),
                    "value": a.get("value"),
                }
                for a in entry["note"].get("answers", [])
            ]
    return entries_


DIARY_PAGES = [
    ("mind:diary", gettext_lazy("Today")),
    ("mind:history", gettext_lazy("Course")),
    ("mind:week", gettext_lazy("Weekly card")),
]


def _nav(subject_id, section: str) -> dict:
    """The two bars of "Psyche" (ADR-0045): overview, diary, one tab per
    switched-on topic with its own pages, topics; the crisis plan apart.
    The second bar shows the pages of the chosen section."""
    topics = [t for t in active(subject_id) if t.pages]
    main = [
        ("overview", "mind:overview", _("Overview")),
        ("diary", "mind:diary", _("Diary")),
        *((t.key, t.pages[0][0], t.name) for t in topics),
        ("topics", "modules:index", _("Modules")),
    ]
    sub = DIARY_PAGES if section == "diary" else next((list(t.pages) for t in topics if t.key == section), [])
    return {"main": main, "sub": sub if len(sub) > 1 else [], "section": section}


def _saved(request, subject_id) -> None:
    """Just "Saved.": no count of days (ADR-0110, decision 5.4 of the design review)."""
    messages.success(request, _("Saved."))


def _page(request, template, current, context, section="diary"):
    return render(request, template, {**context, "psyche": _nav(request.user.subject_id, section), "current": current})


def old_address(request, rest=""):
    """The diary's addresses before ADR-0045."""
    moved = {
        "": "mind:diary",
        "calendar/": "mind:history",
        "week/": "mind:week",
        "topics/": "mind:topics",
        "skills/": "mind:skills",
        "breathe/": "mind:breathe",
        "crisis/": "mind:crisis",
        "activities/": "mind:activities",
    }
    return redirect(moved.get(rest, "mind:history"), permanent=False)


@login_required
def overview(request):
    """Psyche went into the places of the navigation (ADR-0059): the diary's
    course is under History."""
    return redirect("mind:history")


def early(_unused, subject_id) -> list:
    """Early warning signs for the person (ADR-0054), unless switched off."""
    from core.medical import allowed

    from .early import signs
    from .settings_store import get

    if not allowed("early_hints", subject_id):  # a medical part (ADR-0145)
        return []
    try:
        if not get(subject_id).early_hints:
            return []
        return signs(subject_id, timezone.localdate())
    except Exception:  # noqa: BLE001 - a hint never breaks a page
        return []


@login_required
@require_POST
def early_toggle(request):
    from .settings_store import get

    found = get(request.user.subject_id)
    found.early_hints = not found.early_hints
    found.save(update_fields=["early_hints"])
    messages.success(
        request,
        _("Hints from your data are on.")
        if found.early_hints
        else _("Hints from your data are off. You can switch them on again here."),
    )
    return redirect("mind:overview")


def _session_notes(request) -> dict:
    """Notes for the next session (ADR-0051): to whom one can write and what
    one wrote lately."""
    from core.contributions import session_notes

    return session_notes(request.user)


def _scale_shown(found: dict) -> dict:
    q = found["q"]
    return {
        "key": q.key,
        "text": str(q.text),
        "low": str(q.low),
        "high": str(q.high),
        "examples": found["meta"]["examples"],
        "value": found["value"],
    }


def _entry_shown(e: dict) -> dict:
    """One entry as the pages show it (see _present): the ratings with their labels, what was felt and going on,
    the skills and whether they helped, the note."""
    helped = {2: _("helped clearly"), 1: _("helped somewhat"), 0: _("did not help")}
    note = e["note"] or {}
    return {
        "key": e["key"],
        "review": e["kind"] == DAY,
        "time": "" if e["kind"] == DAY else timezone.localtime(e["record"].occurred_at).strftime("%H:%M"),
        "ratings": [
            {"label": str(r["label"]), "value": str(r["value"]), "quiet": r["sensitive"]} for r in e["ratings"]
        ],
        "no_urges": e["no_urges"],
        "skills": [str(label) for label in e["skill_labels"]],
        "helped": str(helped[e["helped"]]) if e.get("helped") in helped and e["skill_labels"] else "",
        "emotions": [str(label) for label in e["emotion_labels"]],
        "context": [str(label) for label in e["context_labels"]],
        "unreadable": bool(note.get("unreadable")),
        "answers": [{"label": str(a["label"]), "value": a["value"] or ""} for a in e.get("note_answers", [])],
        "note": "" if note.get("unreadable") else note.get("note", ""),
    }


def diary_data(request) -> dict:
    """Today, for the API: how are you right now (the sliders of the person's topics), today's entries, the look
    back on the day with what was answered, and the line to help."""
    from django.template.loader import render_to_string

    subject_id = request.user.subject_id
    now = timezone.localtime()
    today = now.date()
    review = entries.day_review(subject_id, today)
    with_tension = any(t.key == "tension" for t in active(subject_id))
    skills_ctx = _skills_context(subject_id) if with_tension else None
    ratings = review["ratings"] if review else {}
    note = review["note"] if review and review["note"] else {}
    texts = {a["q"]: a["value"] for a in note.get("answers", [])}
    todays = [e for e in _present(entries.on_day(subject_id, today), subject_id) if e["kind"] != DAY]
    return {
        "today": today,
        "now": now.strftime("%Y-%m-%dT%H:%M"),
        "evening": now.hour >= EVENING,
        "moment_scales": [_scale_shown(x) for x in scales(MOMENT, subject_id=subject_id)],
        "day_scales": [_scale_shown(x) for x in scales(DAY, ratings, subject_id)],
        "day_levels": [
            {
                "key": q.key,
                "text": str(q.text),
                "yesno": q.kind == YESNO,
                "low": str(q.low),
                "high": str(q.high),
                "maximum": MAXIMUM[q.kind],
                "value": ratings.get(q.key),
            }
            for q in _questions(subject_id, DAY, {LEVEL, YESNO})
        ],
        "day_texts": [
            {"key": q.key, "text": str(q.text), "value": texts.get(q.key, "")}
            for q in _questions(subject_id, DAY, {TEXT})
        ],
        "day_note": note.get("note", ""),
        "reviewed": review is not None,
        "day_skills": sorted(set(review["skills"])) if review else [],
        "day_helped": review["helped"] if review else None,
        "emotions": [
            {"name": str(name), "words": [{"key": k, "label": str(v)} for k, v in words.items()]}
            for name, words in EMOTIONS.values()
        ],
        "context": [{"key": k, "label": str(v)} for k, v in CONTEXT.items()],
        "skills": [
            {"name": str(zone), "words": [{"key": x["key"], "label": str(x["name"])} for x in items]}
            for zone, items in skills_ctx["by_zone"]
            if items
        ]
        if skills_ctx
        else None,
        "todays": [_entry_shown(e) for e in todays],
        "help": render_to_string("mind/_help.html", request=request).strip(),
    }


_DIARY = spa.shell("diary", gettext_lazy("Diary"), width="wide")
_HISTORY = spa.shell("mindhistory", gettext_lazy("Diary"), width="full")
_DAY = spa.shell("mindhistory", gettext_lazy("Diary"), width="wide")
_WEEK = spa.shell("mindweek", gettext_lazy("Weekly card"), width="wide")


@login_required
def diary(request):
    """Today: how are you right now, today's entries, the look back. A page of the app (ADR-0162)."""
    ensure_subject(request.user.subject_id)
    return _DIARY(request)


def month_data(user, month: str = "") -> dict:
    """A month like the calendar of "My values" (ADR-0028): per day mood,
    energy and highest tension, how many moments, whether there is a look
    back or a note; a click opens the day."""
    from datetime import date as date_

    from django.utils import formats
    from django.utils.translation import ngettext

    from health.models import Observation

    subject_id = user.subject_id
    today = timezone.localdate()
    try:
        first = datetime.strptime(month or "", "%Y-%m").date()
        first = min(first, today.replace(day=1))
    except ValueError:
        first = today.replace(day=1)
    start = first - timedelta(days=first.weekday())
    last = (first + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    end = last + timedelta(days=6 - last.weekday())
    codes = {
        "kindly:mind.mood": "mean",
        "kindly:mind.energy": "mean",
        "kindly:mind.tension": "max",
        "kindly:mind.tension_max": "max",
    }
    values: dict = {}
    for row in Observation.objects.filter(
        subject_id=subject_id, day__gte=start, day__lte=end, concept_id__in=list(codes)
    ).values("concept_id", "day", "value"):
        code = "kindly:mind.tension" if row["concept_id"] == "kindly:mind.tension_max" else row["concept_id"]
        values.setdefault((code, row["day"]), []).append(float(row["value"]))
    found = entries.recent(subject_id, start, end)
    moments, reviews, noted = {}, set(), set()
    for e in found:
        d = date_.fromisoformat(e["day"])
        if e["kind"] == DAY:
            reviews.add(d)
        else:
            moments[d] = moments.get(d, 0) + 1
        if e["note"]:
            noted.add(d)

    def summed(code, d):
        numbers = values.get((code, d))
        if not numbers:
            return None
        return round(max(numbers) if code == "kindly:mind.tension" else sum(numbers) / len(numbers))

    weeks, day_ = [], start
    while day_ <= end:
        days = []
        for i in range(7):
            d = day_ + timedelta(days=i)
            marks = []
            if moments.get(d):
                marks.append(ngettext("%(n)s moment", "%(n)s moments", moments[d]) % {"n": moments[d]})
            if d in reviews:
                marks.append(_("look back"))
            if d in noted:
                marks.append("✎")
            days.append(
                {
                    "day": d,
                    "label": formats.date_format(d, "j.")
                    + ("" if d.month == first.month else " " + formats.date_format(d, "M")),
                    "inside": d.month == first.month,
                    "today": d == today,
                    "future": d > today,
                    "mood": summed("kindly:mind.mood", d),
                    "energy": summed("kindly:mind.energy", d),
                    "tension": summed("kindly:mind.tension", d),
                    "marks": " · ".join(marks),
                }
            )
        weeks.append(days)
        day_ += timedelta(days=7)
    previous = (first - timedelta(days=1)).replace(day=1)
    following = (last + timedelta(days=1)) if last < today.replace(day=1) else None
    return {
        "title": formats.date_format(first, "F Y"),
        "weeks": weeks,
        "weekdays": [formats.date_format(start + timedelta(days=i), "l") for i in range(7)],
        "previous": {"month": previous.strftime("%Y-%m"), "name": formats.date_format(previous, "F")},
        "following": {"month": following.strftime("%Y-%m"), "name": formats.date_format(following, "F")}
        if following
        else None,
        "this_month": first == today.replace(day=1),
    }


@login_required
def calendar(request):
    """A month of the diary. A page of the app (ADR-0162)."""
    ensure_subject(request.user.subject_id)
    return _HISTORY(request)


def day_data(user, day: str) -> dict | None:
    """One day: the look back and every moment, with notes; None for no day or one to come."""
    from datetime import date as date_

    from django.utils import formats

    try:
        chosen = date_.fromisoformat(day)
    except ValueError:
        return None
    today = timezone.localdate()
    if chosen > today:
        return None
    previous = chosen - timedelta(days=1)
    following = chosen + timedelta(days=1) if chosen < today else None
    return {
        "day": chosen,
        "title": formats.date_format(chosen, "l, j. F Y"),
        "month": chosen.strftime("%Y-%m"),
        "entries": [_entry_shown(e) for e in _present(entries.on_day(user.subject_id, chosen), user.subject_id)],
        "previous": {"day": previous, "label": formats.date_format(previous, "j.n.")},
        "following": {"day": following, "label": formats.date_format(following, "j.n.")} if following else None,
        "is_today": chosen == today,
    }


@login_required
def day_view(request, day):
    """One day of the diary. A page of the app (ADR-0162)."""
    from datetime import date as date_

    ensure_subject(request.user.subject_id)
    try:
        chosen = date_.fromisoformat(day)
    except ValueError:
        raise Http404 from None
    if chosen > timezone.localdate():
        raise Http404
    return _DAY(request, day)


def _shown(answer):
    question = QUESTIONS.get(answer.get("q"))
    if question is not None and question.kind == YESNO:
        return _("yes") if answer.get("value") else _("no")
    return answer.get("value")


def _helped(post):
    return HELPED.get(post.get("helped"))


def save_moment(request, post) -> str:
    """An entry of the moment from ``post`` (the form's fields): "saved", "nothing" (no slider moved, nothing
    written) or "future". What there is to say goes to the messages. For the pages and the API (mind/api.py)."""
    subject_id = request.user.subject_id
    ensure_subject(subject_id)
    now = timezone.localtime().replace(second=0, microsecond=0, tzinfo=None)
    try:
        at = datetime.fromisoformat(post.get("at")) if post.get("at") else now
    except ValueError:
        at = now
    if at > now:
        messages.error(request, _("The time lies in the future."))
        return "future"
    ratings = _ratings(post, subject_id, MOMENT)
    with_tension = any(t.key == "tension" for t in active(subject_id))
    skills_ctx = _skills_context(subject_id) if with_tension else None
    skills = [s for s in post.getlist("skills") if skills_ctx and s in skills_ctx["keys"]]
    saved = entries.save(
        subject_id,
        kind=MOMENT,
        moment=at,
        ratings=ratings,
        texts={},
        note=post.get("note", ""),
        emotions=post.getlist("emotions"),
        context=post.getlist("context"),
        skills=skills,
        helped=_helped(post) if with_tension else None,
    )
    if saved:
        _saved(request, subject_id)
        _after_saving(request, subject_id, ratings, skills_ctx)
    else:
        messages.error(request, _("Move a slider or write something first."))
    return "saved" if saved else "nothing"


@login_required
@require_POST
def moment(request):
    if save_moment(request, request.POST) == "future":
        return redirect("mind:diary")
    back = request.POST.get("next", "")
    if back.startswith("/topics/") and "//" not in back:  # a topic page (request, 2026-12-07
        return redirect(back)
    return redirect({"home": "home", "overview": "mind:history", "stress": "mind:stress"}.get(back, "mind:diary"))


def save_review(request, post) -> str:
    """The look back on a day from ``post`` (the form's fields): "saved", "nothing" (nothing entered: an earlier
    look back on that day is removed) or "future". One look back per day; saving replaces it. What there is to
    say goes to the messages. For the page's form and the API."""
    subject_id = request.user.subject_id
    ensure_subject(subject_id)
    today = timezone.localdate()
    try:
        chosen = datetime.strptime(post.get("day") or "", "%Y-%m-%d").date()
    except ValueError:
        chosen = today
    if chosen > today:
        messages.error(request, _("The date lies in the future."))
        return "future"
    now = timezone.localtime()
    at = (
        now.replace(second=0, microsecond=0, tzinfo=None)
        if chosen == today
        else datetime.combine(chosen, datetime.min.time().replace(hour=21))
    )
    ratings = _ratings(post, subject_id, DAY)
    texts = {q.key: post.get(q.key, "") for q in _questions(subject_id, DAY, {TEXT})}
    with_tension = any(t.key == "tension" for t in active(subject_id))
    skills_ctx = _skills_context(subject_id) if with_tension else None
    skills = [s for s in post.getlist("skills") if skills_ctx and s in skills_ctx["keys"]]
    saved = entries.save(
        subject_id,
        kind=DAY,
        moment=at,
        ratings=ratings,
        texts=texts,
        note=post.get("note", ""),
        day=chosen,
        skills=skills,
        helped=_helped(post) if with_tension else None,
    )
    if saved:
        _saved(request, subject_id)
        _after_saving(request, subject_id, ratings, None)
    else:
        entries.delete(subject_id, f"day-{chosen.isoformat()}")
        messages.info(request, _("Nothing entered for this day."))
    return "saved" if saved else "nothing"


@login_required
def day(request):
    if request.method != "POST":  # opened directly (e.g. a bookmark): the diary, not an empty page
        return redirect("mind:diary")
    save_review(request, request.POST)
    return redirect("mind:diary")


def delete_entry(request, key: str) -> bool:
    """Deletes one entry of the person's diary by its key; False when there is none."""
    if not ENTRY_KEY.fullmatch(key) or not entries.delete(request.user.subject_id, key):
        return False
    messages.success(request, _("The entry has been deleted."))
    return True


@login_required
@require_POST
def delete(request, key):
    if not delete_entry(request, key):
        raise Http404
    back = request.POST.get("back", "")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", back):
        return redirect("mind:day", day=back)
    return redirect("mind:diary")


# --- Topics -----------------------------------------------------------------------------------------


@login_required
def topics(request):
    """Topics are modules now (ADR-0058)."""
    return redirect("modules:index")


def act_skills(request, post) -> None:
    """What the skills kit can do, from ``post``: "add" an own skill (name, zone), "remove" one from the list,
    "kit_in"/"kit_out", "zone" (move one to another level of tension), "limits" (where medium and high tension
    begin). For the page's forms and the API."""
    subject_id = request.user.subject_id
    stored = settings_store.get(subject_id)
    action = post.get("action")
    if action == "add" and post.get("name", "").strip() and post.get("zone") in ZONES:
        key = f"own-{uuid.uuid4().hex[:8]}"
        name = seal_name(post["name"].strip()[:80], subject_id=subject_id, key=key)
        stored.skills = [*stored.skills, {"key": key, "name": name, "zone": post["zone"]}]
    elif action == "remove":
        stored.skills = [s for s in stored.skills if s.get("key") != post.get("key")]
    elif action in ("kit_in", "kit_out"):
        stored.skills = [
            {**s, "kit": action == "kit_in"} if s.get("key") == post.get("key") else s for s in stored.skills
        ]
    elif action == "zone":
        stored.skills = [
            {**s, "zone": post["zone"]} if s.get("key") == post.get("key") and post.get("zone") in ZONES else s
            for s in stored.skills
        ]
    elif action == "limits":
        try:
            mid, high = int(post.get("mid")), int(post.get("high"))
        except (TypeError, ValueError):
            mid, high = -1, -1
        if 0 < mid < high < 100:
            stored.zones = {"mid": mid, "high": high}
        else:
            messages.error(request, _("The limits must lie between 1 and 99, the first below the second."))
    stored.save(update_fields=["skills", "zones", "updated_at"])


def _seen_text(seen: dict | None) -> str:
    """What the diary of the last twelve months says about one skill: how often used, how it helped, at which
    tension mostly. "" when it was never noted."""
    from django.utils.translation import ngettext

    if not seen:
        return ""
    parts = [ngettext("used once", "used %(n)s times", seen["used"]) % {"n": seen["used"]}]
    if seen["rated"]:
        rated = []
        if seen["clearly"]:
            rated.append(
                ngettext("helped clearly once", "helped clearly %(n)s times", seen["clearly"]) % {"n": seen["clearly"]}
            )
        if seen["somewhat"]:
            rated.append(ngettext("somewhat once", "somewhat %(n)s times", seen["somewhat"]) % {"n": seen["somewhat"]})
        if seen["not"]:
            rated.append(ngettext("did not help once", "did not help %(n)s times", seen["not"]) % {"n": seen["not"]})
        parts.append(", ".join(rated))
    zone = {
        "high": _("mostly at high tension"),
        "mid": _("mostly at medium tension"),
        "low": _("mostly at low tension"),
    }.get(seen.get("zone"))
    if zone:
        parts.append(zone)
    return " · ".join(parts)


def _skill_shown(skill: dict) -> dict:
    return {
        "key": skill["key"],
        "name": str(skill["name"]),
        "text": str(skill.get("text") or ""),
        "caution": bool(skill.get("caution")),
        "kit": bool(skill.get("kit")),
        "seen": _seen_text(skill.get("seen")),
    }


def skills_data(user) -> dict:
    """The skills kit for the API: what experience suggests, the kit by level of tension, all skills, the limits."""
    subject_id = user.subject_id
    ctx = _skills_context(subject_id)
    mine = [s for _z, items in ctx["by_zone"] for s in items]
    seen = experience(entries.recent(subject_id, timezone.localdate() - timedelta(days=365)), ctx["limits"])
    for skill in mine:
        skill["seen"] = seen.get(skill["key"])
    put_in, rarely = suggestions(mine, seen)
    return {
        "put_in": [_skill_shown(x) for x in put_in],
        "rarely": [_skill_shown(x) for x in rarely],
        "kit": [
            {"zone": str(zone), "skills": [_skill_shown(x) for x in items if x["kit"]]}
            for zone, items in ctx["by_zone"]
            if any(x["kit"] for x in items)
        ],
        "all": [{"zone": str(zone), "skills": [_skill_shown(x) for x in items]} for zone, items in ctx["by_zone"]],
        "zones": [{"key": key, "label": str(name)} for key, name in ZONES.items()],
        "caution": str(CAUTION),
        "any_seen": bool(seen),
        "mid": ctx["limits"]["mid"],
        "high": ctx["limits"]["high"],
    }


_SKILLS = spa.shell("skills", gettext_lazy("My skills kit"), width="wide")
_BREATHE = spa.shell("skills", gettext_lazy("Breathing exercise"), width="wide")
_CRISIS = spa.shell("crisis", gettext_lazy("My crisis plan"), width="wide")
_ACTIVITIES = spa.shell("activities", gettext_lazy("Activities"), width="wide")


@login_required
def skills(request):
    """The skills kit is a page of the app (ADR-0162); a form posted here acts the same way."""
    ensure_subject(request.user.subject_id)
    if request.method != "POST":
        return _SKILLS(request)
    act_skills(request, request.POST)
    return redirect("mind:skills")


@login_required
def breathe(request):
    return _BREATHE(request)


# --- Crisis plan ------------------------------------------------------------------------------------


def save_crisis(request, post) -> None:
    """The crisis plan from the form's fields (one per section); an empty plan is removed."""
    subject_id = request.user.subject_id
    stored = settings_store.get(subject_id)
    plan = {key: post.get(key, "").strip()[:3000] for key, _label in CRISIS}
    stored.crisis = notes.encrypt(plan, subject_id=subject_id, ref="crisis-plan") if any(plan.values()) else {}
    stored.save(update_fields=["crisis", "updated_at"])
    messages.success(request, _("Your crisis plan has been saved."))


def crisis_data(request) -> dict:
    """The crisis plan for the API: its sections, the person's skills kit (what helps at high tension first) and
    the contacts chosen for it in the address book. Only the person can see it."""
    from contacts.views import address_book
    from core.modules import active as modules_on

    subject_id = request.user.subject_id
    stored = settings_store.get(subject_id)
    plan, unreadable = {}, False
    if stored.crisis:
        try:
            plan = notes.decrypt(stored.crisis, subject_id=subject_id, ref="crisis-plan")
        except Exception:  # noqa: BLE001
            unreadable = True
    kit = None
    if "skills" in modules_on(request.user):
        order = {HIGH: 0, "mid": 1, "low": 2}
        found = sorted((x for x in named(stored.skills, subject_id) if x["kit"]), key=lambda x: order.get(x["zone"], 3))
        kit = [
            {
                "name": str(x["name"]),
                "zone": str(ZONES.get(x["zone"], "")),
                "text": str(x.get("text") or ""),
                "caution": bool(x.get("caution")),
            }
            for x in found
        ]
    return {
        "sections": [{"key": k, "label": str(label), "value": plan.get(k, "")} for k, label in CRISIS],
        "filled": bool(plan),
        "unreadable": unreadable,
        "kit": kit,
        "caution": str(CAUTION),
        "people": [
            {"name": e["name"], "organisation": e["organisation"], "phone": e["phone"]}
            for e in address_book(subject_id)
            if e["contact"].in_crisis_plan
        ],
    }


@login_required
def crisis(request):
    """The crisis plan is a page of the app (ADR-0162); a form posted here saves it the same way."""
    ensure_subject(request.user.subject_id)
    if request.method != "POST":
        return _CRISIS(request)
    save_crisis(request, request.POST)
    return redirect("mind:crisis")


# --- Activities ---------------------------------------------------------------------------------------


def act_activities(request, post) -> None:
    """What the activities page can do, from ``post``: "plan" one (title, day, life area), and with the "key" of
    one of the person's "done"/"skipped" (with pleasure and sense of achievement, 0 to 10) or "remove"."""
    subject_id = request.user.subject_id
    action = post.get("action")
    key = post.get("key", "")
    if action == "plan":
        try:
            day_ = date.fromisoformat(post.get("day") or "")
        except ValueError:
            day_ = timezone.localdate()
        if post.get("title", "").strip():
            acts.plan(subject_id, post["title"], day_, post.get("area", ""))
            messages.success(request, _("Planned."))
    elif action in ("done", "skipped") and ACT_KEY.fullmatch(key):

        def level(name):
            try:
                value = int(post.get(name))
            except (TypeError, ValueError):
                return None
            return value if 0 <= value <= 10 else None

        acts.finish(subject_id, key, done=action == "done", pleasure=level("pleasure"), mastery=level("mastery"))
        messages.success(request, _("Noted.") if action == "done" else _("Noted. Not doing something is okay too."))
    elif action == "remove" and ACT_KEY.fullmatch(key):
        acts.remove(subject_id, key)


def activities_data(user) -> dict:
    """The activities of the last and the coming week, for the API: due, coming up, finished."""
    from django.utils import formats

    today = timezone.localdate()
    found = acts.listed(user.subject_id, today - timedelta(days=7), today + timedelta(days=7))

    def shown(a) -> dict:
        return {
            "key": a["key"],
            "title": a["title"],
            "when": formats.date_format(a["day"], "D, j.n.") + (f" · {a['area']}" if a["area"] else ""),
            "day": formats.date_format(a["day"], "D, j.n."),
            "skipped": a["status"] == "skipped",
            "pleasure": a["pleasure"],
            "mastery": a["mastery"],
        }

    return {
        "today": today,
        "open": [shown(a) for a in found if a["status"] == "planned" and a["day"] <= today],
        "coming": [shown(a) for a in found if a["status"] == "planned" and a["day"] > today],
        "finished": [shown(a) for a in found if a["status"] != "planned"][::-1],
        "areas": [{"key": key, "label": str(name)} for key, name in LIFE_AREAS.items()],
    }


@login_required
def activities(request):
    """The activities are a page of the app (ADR-0162); a form posted here acts the same way."""
    ensure_subject(request.user.subject_id)
    if request.method != "POST":
        return _ACTIVITIES(request)
    act_activities(request, request.POST)
    return redirect("mind:activities")


# --- Weekly card --------------------------------------------------------------------------------------


def week_data(user, offset: int = 0) -> dict:
    """The weekly card for the API: the week's rows, as the person sees them (with the rows on urges)."""
    from django.utils import formats

    offset = max(-52, min(0, offset))
    start = monday(timezone.localdate()) + timedelta(weeks=offset)
    card = build_week(user.subject_id, start, with_urges=True)
    days = card["days"]
    return {
        "offset": offset,
        "title": _("Weekly card %(start)s–%(end)s")
        % {"start": formats.date_format(days[0], "j.n."), "end": formats.date_format(days[6], "j.n.Y")},
        "mood": card["summary"]["mood"],
        "instability": card["summary"]["instability"],
        "moments": card["summary"]["moments"],
        "days": [formats.date_format(d, "D j.n.") for d in days],
        "rows": [
            {
                "label": str(row["label"]),
                "cells": ["" if c is None else str(c) for c in row["cells"]],
                "context": bool(row.get("context")),
            }
            for row in card["rows"]
        ],
    }


@login_required
def week(request):
    """The weekly card. A page of the app (ADR-0162)."""
    ensure_subject(request.user.subject_id)
    return _WEEK(request)


diary.spa_frame = "diary"  # type: ignore[attr-defined]  # addresses of the app (core.spa.routes)
skills.spa_frame = "skills"  # type: ignore[attr-defined]
breathe.spa_frame = "skills"  # type: ignore[attr-defined]
crisis.spa_frame = "crisis"  # type: ignore[attr-defined]
activities.spa_frame = "activities"  # type: ignore[attr-defined]
calendar.spa_frame = "mindhistory"  # type: ignore[attr-defined]
day_view.spa_frame = "mindhistory"  # type: ignore[attr-defined]
week.spa_frame = "mindweek"  # type: ignore[attr-defined]
