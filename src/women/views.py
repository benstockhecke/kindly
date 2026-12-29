"""Women's health (ADR-0053): one page, its content following the phase of life."""

from __future__ import annotations

import calendar
from datetime import date, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from core import circumstances, spa
from core.numbers import shown
from core.rls import ensure_subject

from . import cycle, pregnancy
from . import menopause as M
from . import service as S
from .models import PHASES

PHASE_MODULE = {
    "cycle": "cycle",
    "trying": "fertility",
    "pregnant": "pregnancy",
    "postpartum": "postpartum",
    "menopause": "menopause",
}


def _disturbed(subject_id, day) -> bool:
    """Fever or a phase of being ill on the day (ADR-0164): the basal temperature is then not reliable, as in
    every method that reads the cycle from it."""
    from illness.service import fever_days, sick_days

    return bool(fever_days(subject_id, day, day) or sick_days(subject_id, day, day))


def _date(value):
    try:
        return date.fromisoformat(value) if value else None
    except ValueError:
        return None


def _int(value, low, high):
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number if low <= number <= high else None


def _float(value, low, high):
    from core.numbers import parse_or_none

    number = parse_or_none(value)
    return number if number is not None and low <= number <= high else None


def _month(subject_id, month: date, today: date, info: dict) -> list:
    first = month.replace(day=1)
    last = first.replace(day=calendar.monthrange(first.year, first.month)[1])
    entries = S.month_entries(subject_id, first - timedelta(days=7), last + timedelta(days=7))
    start = first - timedelta(days=first.weekday())
    predicted = set()
    if info.get("next_from") and info.get("period_days"):
        day = info["next"]
        predicted = {day + timedelta(days=i) for i in range(info["period_days"])}
    weeks = []
    while start <= last:
        days = []
        for i in range(7):
            day = start + timedelta(days=i)
            e = entries.get(day, {})
            days.append(
                {
                    "day": day,
                    "inside": day.month == first.month,
                    "today": day == today,
                    "bleeding": e.get("bleeding"),
                    "marks": bool(e),
                    "predicted": day in predicted and day > today,
                    "future": day > today,
                }
            )
        weeks.append(days)
        start += timedelta(days=7)
    return weeks


def save_settings(request, post) -> None:
    """The phase of life, the due date (or the first day of the last period) and the day of the birth."""
    due = _date(post.get("due"))
    if not due and _date(post.get("lmp")):
        due = _date(post.get("lmp")) + timedelta(days=pregnancy.DAYS)
    S.save_settings(request.user.subject_id, post.get("phase"), due, _date(post.get("birth")))
    messages.success(request, _("Saved."))


def save_day(request, post) -> date:
    """The entry of a day (not in the future) from the form's fields; the day."""
    today = timezone.localdate()
    day = min(_date(post.get("day")) or today, today)
    S.save_entry(
        request.user.subject_id,
        day,
        {
            "bleeding": _int(post.get("bleeding"), 0, 4),
            "cramps": _int(post.get("cramps"), 0, 3),
            "symptoms": [s for s in post.getlist("symptom") if s in S.SYMPTOMS + S.MENOPAUSE_SYMPTOMS],
            "bbt": _float(post.get("bbt"), 35, 38.5),
            "lh": _int(post.get("lh"), 0, 1),
            "hot_flushes": _int(post.get("hot_flushes"), 0, 50),
            "night_sweats": _int(post.get("night_sweats"), 0, 3),
            "hot_flush_severity": _int(post.get("hot_flush_severity"), 1, 3),
            "hot_flush_bother": _int(post.get("hot_flush_bother"), 0, 3),
            "triggers": [t for t in post.getlist("trigger") if t in M.TRIGGERS],
        },
    )
    messages.success(request, _("Saved."))
    return day


def suggest_strength(request) -> None:
    """Z1: strength training on two days a week as a suggestion in the week plan, never a duty."""
    from datetime import time

    from planner.suggest import topic_routine

    added = topic_routine(
        request.user.subject_id,
        "menopause-strength",
        str(_("Strength training")),
        str(
            _(
                "A suggestion from your menopause topic: two days a week strengthen muscles and "
                "bones. Take it, change the days or decline it."
            )
        ),
        (1, 4),
        time(18, 0),
        time(18, 45),
    )
    messages.success(
        request,
        _("Two suggestions wait in your week plan; you decide.")
        if added
        else _("The suggestion is already in your week plan."),
    )


def into_calendar(request, post) -> None:
    """A checkup of the pregnancy into the calendar, as an all-day entry on the first day of its window."""
    from planner.entry import seal
    from planner.models import PlanEntry

    day = _date(post.get("day"))
    label = (post.get("label") or "").strip()[:200]
    if day and label:
        entry = PlanEntry(subject_id=request.user.subject_id, day=day, kind="appointment")
        seal(entry, label, _("From women's health: please make an appointment."))
        entry.save()
        messages.success(request, _("In your calendar on %(day)s.") % {"day": day.strftime("%d.%m.%Y")})


def _phase(user, settings, menopause: bool) -> tuple[str | None, list, str]:
    """(the phase the page shows, the phases to choose from, where to go instead: "" to stay)."""
    from core.modules import active

    on = active(user)
    # The menopause has its own page; the other one holds cycle and pregnancy.
    allowed = [k for k, _label in PHASES if PHASE_MODULE[k] in on and k != "menopause"]
    if menopause:
        return ("menopause", allowed, "") if "menopause" in on else (None, allowed, "women:index")
    if not allowed and "menopause" in on:
        return None, allowed, "women:menopause"
    phase = settings.get("phase", "cycle")
    return (phase if phase in allowed else (allowed[0] if allowed else "cycle")), allowed, ""


def page_data(
    user, menopause: bool = False, wanted_day: str = "", wanted_month: str = "", wanted_tab: str = ""
) -> dict | None:
    """Women's health for the API: the cycle and pregnancy page, or the menopause page with its three tabs. What
    stands there about the cycle, the pregnancy or a comparison are the product's words. None when this page is
    not the person's (the module is off)."""
    from django.urls import reverse
    from django.utils import formats
    from django.utils.translation import ngettext

    from core.modules import active

    subject_id = user.subject_id
    today = timezone.localdate()
    settings = S.settings(subject_id)
    phase, allowed, elsewhere = _phase(user, settings, menopause)
    if phase is None or elsewhere:
        return None
    on = active(user)
    day = min(_date(wanted_day) or today, today)
    month = (_date((wanted_month or "") + "-01") or today).replace(day=1)
    tab = wanted_tab if phase == "menopause" and wanted_tab in dict(TAB_KEYS) else "today"
    entry = S.entry(subject_id, day) or {}

    def short(d) -> str:
        return formats.date_format(d, "SHORT_DATE_FORMAT")

    def levels(found) -> list[dict]:
        return [{"value": value, "label": str(label)} for value, label in found]

    data: dict = {
        "phase": phase,
        "phases": [{"key": k, "label": str(label)} for k, label in PHASES if k in allowed],
        "due": settings.get("due"),
        "birth": settings.get("birth"),
        "day": day,
        "today": today,
        "day_title": "" if day == today else formats.date_format(day, "l, j. F"),
        "tab": tab,
        "tabs": [{"key": k, "label": str(label), "icon": icon} for k, label, icon in MENOPAUSE_TABS]
        if phase == "menopause"
        else [],
        "entry": {
            "bleeding": entry.get("bleeding"),
            "cramps": entry.get("cramps"),
            "symptoms": list(entry.get("symptoms") or []),
            "bbt": "" if entry.get("bbt") is None else str(entry["bbt"]).replace(".", ","),
            "bbt_disturbed": _disturbed(user.subject_id, day),
            "lh": entry.get("lh"),
            "hot_flushes": entry.get("hot_flushes"),
            "night_sweats": entry.get("night_sweats"),
            "hot_flush_severity": entry.get("hot_flush_severity"),
            "hot_flush_bother": entry.get("hot_flush_bother"),
            "triggers": list(entry.get("triggers") or []),
        },
        "bleeding_levels": levels(BLEEDING_LEVELS),
        "cramp_levels": levels(CRAMP_LEVELS),
        "symptoms": [
            {"key": k, "label": str(SYMPTOM_LABELS[k])}
            for k in (S.MENOPAUSE_SYMPTOMS if phase == "menopause" else S.SYMPTOMS)
        ],
        "triggers": [{"key": k, "label": str(label)} for k, label in M.TRIGGERS.items()],
        "cycle": None,
        "calendar": None,
        "pregnancy": None,
        "after": None,
        "last_bleeding": "",
        "insight": None,
        "body": None,
    }
    if phase in ("cycle", "trying") or (phase == "menopause" and tab == "insight"):
        info = cycle.summary(subject_id, today)
        if phase != "menopause":
            lines = []
            if info.get("last"):
                if info.get("day_of_cycle"):
                    lines.append(
                        _("Day %(n)s of the cycle (period began on %(date)s).")
                        % {"n": info["day_of_cycle"], "date": formats.date_format(info["last"]["start"], "j. F")}
                    )
                if info.get("next"):
                    said = {"date": formats.date_format(info["next"], "l, j. F")}
                    if info["shortest"] != info["longest"]:
                        lines.append(
                            _("Next period around %(date)s (between %(from)s and %(to)s).")
                            % {
                                **said,
                                "from": formats.date_format(info["next_from"], "j.n."),
                                "to": formats.date_format(info["next_to"], "j.n."),
                            }
                        )
                        note = _(
                            "Your cycles: usually %(typical)s days (%(shortest)s to %(longest)s), periods of about "
                            "%(days)s days."
                        ) % {**{k: info[k] for k in ("typical", "shortest", "longest")}, "days": info["period_days"]}
                    else:
                        lines.append(_("Next period around %(date)s.") % said)
                        note = _("Your cycles: %(typical)s days, periods of about %(days)s days.") % {
                            "typical": info["typical"],
                            "days": info["period_days"],
                        }
                    lines.append(note)
            data["cycle"] = {"known": bool(info.get("last")), "lines": lines}
        previous = (month - timedelta(days=1)).replace(day=1)
        following = (month.replace(day=28) + timedelta(days=4)).replace(day=1)
        weeks = _month(subject_id, month, today, info)
        data["calendar"] = {
            "title": formats.date_format(month, "F Y"),
            "month": month.strftime("%Y-%m"),
            "chosen": bool(wanted_month),
            "previous": {"month": previous.strftime("%Y-%m"), "name": formats.date_format(previous, "F")},
            "following": {"month": following.strftime("%Y-%m"), "name": formats.date_format(following, "F")},
            "weekdays": [
                {"short": formats.date_format(d["day"], "D"), "long": formats.date_format(d["day"], "l")}
                for d in weeks[0]
            ],
            "weeks": [
                [
                    {
                        "day": d["day"],
                        "label": formats.date_format(d["day"], "j."),
                        "inside": d["inside"],
                        "today": d["today"],
                        "future": d["future"],
                        "state": "period" if (d["bleeding"] or 0) >= 2 else ("spotting" if d["bleeding"] == 1 else ""),
                        "predicted": d["predicted"],
                        "marks": d["marks"] and not d["bleeding"],
                    }
                    for d in week
                ]
                for week in weeks
            ],
        }
    if phase == "pregnant" and settings.get("due"):
        info = pregnancy.week(settings["due"], today)
        left = ""
        if info["left"] >= 0:
            left = ngettext(
                "%(n)s day left until the due date (%(date)s).",
                "%(n)s days left until the due date (%(date)s).",
                info["left"],
            ) % {"n": info["left"], "date": formats.date_format(settings["due"], "j. F Y")}
        data["pregnancy"] = {
            "title": _("Week %(w)s+%(d)s") % {"w": info["weeks"], "d": info["days"]}
            + " · "
            + _("%(t)s. trimester") % {"t": info["trimester"]},
            "left": (left + " " + pregnancy.checkup_rhythm(info["weeks"]) + ".").strip(),
            "checkups": [
                {
                    "label": str(c["label"]),
                    "span": _("weeks %(a)s to %(b)s (%(from)s to %(to)s)")
                    % {
                        "a": c["first"],
                        "b": c["last"],
                        "from": formats.date_format(c["from"], "j.n."),
                        "to": formats.date_format(c["to"], "j.n.Y"),
                    },
                    "now": c["now"],
                    "past": c["past"],
                    "day": c["from"],
                }
                for c in pregnancy.checkups(settings["due"], today)
            ],
        }
    if phase == "postpartum" and settings.get("birth"):
        found = pregnancy.after_birth(settings["birth"], today)
        data["after"] = {
            "title": _("%(w)s weeks and %(d)s days after the birth") % {"w": found["weeks"], "d": found["days"]},
            "childbed": found["childbed"],
        }
    if phase == "menopause":
        found = _menopause(subject_id, today, on, tab)
        if tab == "today" and found.get("last_bleeding"):
            n = found["months_since"]
            data["last_bleeding"] = ngettext(
                "Last bleeding: %(date)s (%(n)s month ago).", "Last bleeding: %(date)s (%(n)s months ago).", n
            ) % {"date": short(found["last_bleeding"]), "n": n}
        elif tab == "insight":
            verdicts = {
                "clear": _("clearly different"),
                "maybe": _("perhaps different; more days would tell"),
            }
            data["insight"] = {
                "trigger_days": [
                    {
                        "label": str(t["label"]),
                        "on_days": f"{shown(t['with'], 1)} ({t['n_with']})",
                        "other_days": f"{shown(t['without'], 1)} ({t['n_without']})",
                    }
                    for t in found["trigger_days"]
                ],
                "since_meds": [
                    {
                        "title": _("Since %(name)s (%(date)s)") % {"name": m["name"], "date": short(m["start"])},
                        "rows": [
                            {
                                "text": f"{r['concept'].name}: "
                                + _("%(before)s in the four weeks before, %(since)s since")
                                % {"before": shown(r["result"]["before"], 1), "since": shown(r["result"]["during"], 1)},
                                "verdict": str(verdicts.get(r["verdict"], _("no clear difference"))),
                                "clear": r["verdict"] == "clear",
                            }
                            for r in m["rows"]
                        ],
                    }
                    for m in found["since_meds"]
                ],
                "presets": [
                    {"label": str(p.title), "href": f"{reverse('goals:experiments')}?preset={p.key}#new-experiment"}
                    for p in found["presets"]
                ],
            }
        elif tab == "body":
            from health.units import label as unit_label

            body = found["body"]
            pressure = body.get("pressure")
            data["body"] = {
                "strength": ""
                if body["strength"] is None
                else _("Strength training: %(n)s days a week (last four weeks)") % {"n": shown(body["strength"])},
                "pressure": _("Blood pressure: %(s)s/%(d)s mmHg on average (last 30 days, %(n)s measurements)")
                % {"s": pressure["systolic"], "d": pressure["diastolic"], "n": pressure["n"]}
                if pressure
                else "",
                "lab": [
                    f"{row['name']}: {row['value']} {unit_label(row['unit']) or ''} ({short(row['day'])})"
                    for row in body.get("lab") or []
                ],
                "lab_on": found["lab_on"],
                "strength_offer": found["strength_offer"],
                "reminders": [
                    {"key": r["key"], "name": str(r["name"]), "on": r["on"]} for r in found.get("reminders") or []
                ],
            }
    return data


_CYCLE = spa.shell("women", gettext_lazy("Cycle and pregnancy"), width="wide")
_MENOPAUSE = spa.shell("menopause", gettext_lazy("Menopause"), width="wide")


@login_required
def menopause_page(request):
    """The menopause as a page of its own (ADR-0067): the topic leads here,
    whatever phase the cycle page is set to."""
    return index(request, menopause=True)


@login_required
def index(request, menopause: bool = False):
    """Women's health: pages of the app (ADR-0162); a form posted here acts the same way."""
    if not request.user.womens_health:
        raise Http404
    subject_id = request.user.subject_id
    ensure_subject(subject_id)
    if request.method == "POST":
        if request.POST.get("action") == "strength":
            suggest_strength(request)
            return redirect("planner:week")
        if request.POST.get("action") == "settings":
            save_settings(request, request.POST)
            return redirect("women:index")
        day = save_day(request, request.POST)
        return redirect(f"{request.path}?d={day.isoformat()}")
    _phase_shown, _allowed, elsewhere = _phase(request.user, S.settings(subject_id), menopause)
    if elsewhere:
        return redirect(elsewhere)
    return (_MENOPAUSE if menopause else _CYCLE)(request)


index.spa_frame = "women"  # type: ignore[attr-defined]  # addresses of the app (core.spa.routes)
menopause_page.spa_frame = "menopause"  # type: ignore[attr-defined]


def _menopause(subject_id, today, on, tab) -> dict:
    """The menopause part of the page (ADR-0062), one tab at a time: the
    day's entry; the person's own comparisons and self-experiments; heart,
    bones and mood with the reminders."""
    found = {"triggers": list(M.TRIGGERS.items())}
    if tab == "today":
        last = M.last_bleeding(subject_id, today)
        found.update({"last_bleeding": last, "months_since": M.months_since(last, today) if last else None})
    elif tab == "insight":
        from goals.presets import for_module

        found.update(
            {
                "trigger_days": M.triggers(subject_id, today),
                "presets": for_module(on, "menopause") if "goals" in on else [],
                "since_meds": M.since_medication(subject_id, today) if "meds" in on else [],
            }
        )
    else:
        from planner.suggest import topic_suggested

        found.update(
            {
                "body": M.heart_and_bones(subject_id, today),
                "lab_on": "lab" in on,
                # no new training plan while ill, just well again or dividing one's energy (ADR-0179)
                "strength_offer": not topic_suggested(subject_id, "menopause-strength")
                and not circumstances.of(subject_id, today) & {"ill", "recovering", "pacing"},
            }
        )
        if "questionnaires" in on:
            from questionnaires.instruments import INSTRUMENTS
            from questionnaires.views import _reminder

            found["reminders"] = [
                {"key": key, "name": INSTRUMENTS[key].name, "on": _reminder(subject_id, key) is not None}
                for key in ("mrs", "phq9")
            ]
    return found


@login_required
def to_calendar(request):
    """A checkup of the pregnancy into the calendar, as an all-day entry on
    the first day of its window."""
    if request.method != "POST" or not request.user.womens_health:
        raise Http404
    into_calendar(request, request.POST)
    return redirect("women:index")


BLEEDING_LEVELS = [
    (0, gettext_lazy("none")),
    (1, gettext_lazy("spotting")),
    (2, gettext_lazy("light")),
    (3, gettext_lazy("medium")),
    (4, gettext_lazy("heavy")),
]
CRAMP_LEVELS = [
    (0, gettext_lazy("none")),
    (1, gettext_lazy("mild")),
    (2, gettext_lazy("noticeable")),
    (3, gettext_lazy("strong")),
]
# The menopause page in three tabs (ADR-0062): the daily entry comes first.
MENOPAUSE_TABS = [
    ("today", gettext_lazy("Today"), "notebook-pen"),
    ("insight", gettext_lazy("Evaluation"), "chart-spline"),
    ("body", gettext_lazy("Heart and mood"), "heart-pulse"),
]
TAB_KEYS = [(k, label) for k, label, _icon in MENOPAUSE_TABS]

SYMPTOM_LABELS = {
    "headache": gettext_lazy("Headache"),
    "breasts": gettext_lazy("Tender breasts"),
    "bloating": gettext_lazy("Bloating"),
    "acne": gettext_lazy("Skin, acne"),
    "mood_swings": gettext_lazy("Mood swings"),
    "tired": gettext_lazy("Tired"),
    "cravings": gettext_lazy("Cravings"),
    "back_pain": gettext_lazy("Back pain"),
    "sleep": gettext_lazy("Sleep problems"),
    "joints": gettext_lazy("Joint and muscle pain"),
    "low_mood": gettext_lazy("Low mood"),
    "irritable": gettext_lazy("Irritable"),
    "anxious": gettext_lazy("Anxious, restless"),
    "exhausted": gettext_lazy("Exhausted"),
    "focus": gettext_lazy("Forgetful, hard to concentrate"),
    "palpitations": gettext_lazy("Heart racing"),
    "dryness": gettext_lazy("Vaginal dryness"),
    "bladder": gettext_lazy("Bladder problems"),
    "libido": gettext_lazy("Less desire for sex"),
}
