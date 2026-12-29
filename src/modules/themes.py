"""
My topics (ADR-0067): one page per life situation the person chose, reached
from the bottom bar. A topic shows when its own module is on, or, for the
topics without a module of their own (sleep, training, weight, chronic
illness), when its whole package is on.

Every topic page has the same order, about one tablet screen long: the
entry for today, "how you are doing" (the last four weeks against the four
before), what helps (tools, ready-made self-experiments). Topics with a rich
page of their own (stress, the women's pages) lead straight to it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta
from statistics import mean

from django.utils.translation import gettext_lazy as _

from core.modules import PACKAGES


@dataclass(frozen=True)
class Theme:
    key: str  # the package's key
    title: object
    icon: str
    modules: tuple = ()  # any of them on: the topic shows
    page: str = ""  # a page of its own; empty: the common topic page
    pages: tuple = ()  # further pages that belong to the topic (navigation)
    entry: tuple = ()  # (label, url name, anchor)
    numbers: tuple = ()  # concept codes
    tools: tuple = field(default_factory=tuple)  # (title, text, icon, url name, modules needed)
    # Without a module of its own: this module switched on alone also shows the
    # topic (usability review 2026-12-06: sleep on, but "no topic yet").
    lead: tuple = ()
    # The entry of the day, first on the start page's "Today" (Zielgruppen Z1: the diary first, a watch is
    # optional): (label, url name).
    daily: tuple = ()

    @property
    def url_name(self) -> str:
        return self.page or f"theme_{self.key}"

    def shown(self, on: set, packages: set | None = None) -> bool:
        """With a building block of its own: when that is on; otherwise when
        the person switched its package on (ADR-0070)."""
        if self.modules:
            return bool(set(self.modules) & on)
        if packages is not None and self.key in packages:
            return True
        lead = set(self.lead) & on
        if lead and packages is not None:
            # a module that is on only because another chosen package brings it does not make this a topic of
            # the person (UXP-09: menopause brings training, "Training" appeared as a topic)
            brought = {m for k in packages if k in PACKAGES and k != self.key for m in PACKAGES[k].modules}
            return bool(lead - brought)
        if lead:
            return True
        if packages is not None:
            return False
        return set(PACKAGES[self.key].modules) <= on


REPORT = (
    _("Report for an appointment"),
    _("One page for your doctor or therapist"),
    "notebook-pen",
    "visit:report",
    ("visit",),
)
CRISIS = (_("My crisis plan"), _("Warning signs, what helps, whom to call"), "life-buoy", "mind:crisis", ("crisis",))
QUESTIONNAIRES = (
    _("Questionnaires"),
    _("PHQ-9, GAD-7 and others"),
    "clipboard-list",
    "questionnaires:index",
    ("questionnaires",),
)
GOALS = (
    _("Self-experiments"),
    _("Try a change and see what it does"),
    "flask-conical",
    "goals:experiments",
    ("goals",),
)
MEDS = (_("Medication plan"), _("Your medications and times"), "pill", "meds:index", ("meds",))

THEMES = (
    # In the order of the areas of life on the packages page (ADR-0068).
    Theme(
        "depression",
        _("Low mood"),
        "sunrise",
        ("activities",),
        pages=("mind:activities",),
        entry=(_("How are you today?"), "mind:diary", ""),
        numbers=("kindly:mind.mood", "kindly:mind.energy", "kindly:q.phq9"),
        tools=(
            (_("Activities"), _("Small things that do you good"), "sun", "mind:activities", ("activities",)),
            (_("Diary course"), _("Your mood over the weeks"), "smile", "mind:history", ("diary",)),
            QUESTIONNAIRES,
            CRISIS,
            (_("Plan and tasks"), _("Tasks from your therapy"), "list-checks", "careplan:index", ("plan",)),
            REPORT,
        ),
    ),
    Theme(
        "tension",
        _("Tension"),
        "waves",
        ("skills",),
        pages=("mind:skills", "mind:breathe"),
        entry=(_("How tense are you?"), "mind:diary", ""),
        numbers=("kindly:mind.tension", "kindly:mind.tension_max"),
        tools=(
            (_("My skills"), _("What helps at which tension"), "hand-heart", "mind:skills", ("skills",)),
            (_("Breathing exercise"), _("Slow breathing with a rhythm"), "wind", "mind:breathe", ("skills",)),
            (_("Week card"), _("Your week at a glance"), "calendar", "mind:week", ("diary",)),
            CRISIS,
            REPORT,
        ),
    ),
    Theme("stress", _("Stress"), "gauge", ("stress",), page="mind:stress", pages=("mind:calm", "mind:calm_exercise")),
    Theme("bloodpressure", _("High blood pressure"), "square-activity", ("bloodpressure",), page="selfcare:pressure"),
    Theme(
        "weight",
        _("Overweight"),
        "scale",
        entry=(_("Enter your weight"), "health:own", "?open=body#area-body"),
        numbers=("loinc:29463-7", "kindly:nutrition.energy", "loinc:41950-7"),
        tools=(
            (_("Meals"), _("What you ate, and the energy balance"), "utensils", "health:meals", ("nutrition",)),
            GOALS,
        ),
    ),
    Theme(
        "underweight",
        _("Underweight"),
        "trending-up",
        entry=(_("Enter your weight"), "health:own", "?open=body#area-body"),
        numbers=("loinc:29463-7", "kindly:nutrition.energy"),
        tools=(
            (_("Meals"), _("What you ate, and the energy balance"), "utensils", "health:meals", ("nutrition",)),
            GOALS,
            REPORT,
        ),
    ),
    Theme(
        "eating",
        _("Eating mindfully"),
        "apple",
        lead=("nutrition",),
        numbers=(
            "kindly:nutrition.energy",
            "kindly:nutrition.protein",
            "kindly:nutrition.fibre",
            "kindly:nutrition.sugar",
        ),
        tools=((_("Meals"), _("What you ate, and the energy balance"), "utensils", "health:meals", ("nutrition",)),),
    ),
    Theme(
        "pain",
        _("Chronic pain"),
        "bone",
        ("pain",),
        entry=(_("How strong is the pain?"), "mind:diary", ""),
        numbers=("kindly:body.pain", "kindly:body.pain_max", "kindly:body.pain_interference"),
        tools=(MEDS, (_("Diary course"), _("Your pain over the weeks"), "bandage", "mind:history", ("diary",)), REPORT),
    ),
    Theme("sleepcare", _("Sleep problems"), "bed", ("sleepcare",), page="selfcare:sleep"),
    Theme(
        "sleep",
        _("Sleep apnoea"),
        "bed-double",
        lead=("cpap",),
        numbers=("loinc:93832-4", "kindly:sleep.score", "kindly:cpap.usage", "kindly:cpap.ahi"),
        tools=((_("Nights"), _("Every night with its phases"), "moon", "health:nights", ("sleep",)), GOALS, REPORT),
    ),
    Theme(
        "women",
        _("Cycle and pregnancy"),
        "flower-2",
        ("cycle", "fertility", "pregnancy", "postpartum"),
        page="women:index",
        pages=("women:to_calendar",),
    ),
    Theme("shiftwork", _("Shift work"), "calendar-clock", ("shifts",), page="shifts:index"),
    Theme(
        "energy",
        _("Dividing your energy"),
        "battery-medium",
        ("energy",),
        page="energy:index",
        daily=(_("Energy now"), "energy:index"),
    ),
    Theme(
        "adhd",
        _("Everyday life and focus"),
        "list-todo",
        ("focus",),
        page="focus:index",
        daily=(_("Today at a glance"), "focus:index"),
    ),
    Theme(
        "headache",
        _("Headaches"),
        "zap",
        ("headache",),
        page="headache:index",
        daily=(_("Note a headache"), "headache:index"),
    ),
    Theme("glucose", _("Glucose in view"), "droplets", ("glucose",), page="glucose:index"),
    Theme(
        "recovery",
        _("Recovery with counselling"),
        "sprout",
        ("recovery",),
        page="recovery:index",
        pages=("recovery:plan",),  # every page has a place (ADR-0167)
        daily=(_("Recovery today"), "recovery:index"),
    ),
    Theme(
        "smokefree",
        _("Stopping smoking"),
        "cigarette-off",
        ("smokefree",),
        page="consumption:smokefree",
        daily=(_("Cravings today"), "consumption:smokefree"),
    ),
    Theme(
        "alcohol",
        _("Less alcohol"),
        "glass-water",
        ("alcohol",),
        page="consumption:alcohol",
        daily=(_("Drinks today"), "consumption:alcohol"),
    ),
    Theme(
        "menopause",
        _("Menopause"),
        "thermometer-sun",
        ("menopause",),
        page="women:menopause",
        daily=(_("Hot flushes today"), "women:menopause"),
    ),
    Theme("men", _("Men's health"), "mars", ("men", "sexuality"), page="selfcare:men"),
    Theme(
        "checkups",
        _("Check-ups"),
        "calendar-check",
        ("checkups",),
        page="selfcare:checkups",
        pages=("selfcare:checkup_calendar",),
    ),
    Theme(
        "chronic",
        _("Treatment"),
        "pill-bottle",
        numbers=("loinc:8480-6", "loinc:8462-4"),
        tools=(
            MEDS,
            (_("Plan and tasks"), _("Measuring and other tasks"), "list-checks", "careplan:index", ("plan",)),
            (_("Laboratory"), _("Your laboratory values"), "test-tube", "health:lab", ("lab",)),
            REPORT,
            (_("Emergency card"), _("Allergies, illnesses, whom to call"), "siren", "visit:emergency", ("emergency",)),
        ),
    ),
    Theme(
        "fitness",
        _("Training"),
        "bike",
        lead=("training",),
        numbers=("loinc:41950-7", "loinc:40443-4", "kindly:hrv.night_rmssd"),
        tools=(
            (_("Trainings"), _("Every training with its load"), "dumbbell", "health:trainings", ("training",)),
            GOALS,
        ),
    ),
)


def _defined() -> tuple:
    """Themes defined by a file (ADR-0143): the common topic page; the entry is the diary when one of its building
    blocks asks there, the numbers are those blocks' ratings."""
    from core.definitions import of_type
    from mind.topics import TOPICS

    found = []
    for d in of_type("theme"):
        asked = [TOPICS[m] for m in d.data["modules"] if m in TOPICS and TOPICS[m].questions]
        numbers = tuple(q.concept for t in asked for q in t.questions if q.concept)
        entry = (_("How are you today?"), "mind:diary", "") if asked else ()
        found.append(
            Theme(d.key, d.text("name"), d.data["icon"], lead=tuple(t.key for t in asked), entry=entry, numbers=numbers)
        )
    return tuple(found)


THEMES = (*THEMES, *_defined())
BY_KEY = {t.key: t for t in THEMES}
WEEKS = 4


def mine(on: set, packages: set | None = None) -> list[Theme]:
    return [t for t in THEMES if t.shown(on, packages)]


def how_you_are(subject_id, codes, today) -> list[dict]:
    """Each value: the mean of the last four weeks and of the four before."""
    from goals.service import daily
    from health.models import Concept

    start = today - timedelta(days=7 * WEEKS - 1)
    before = start - timedelta(days=7 * WEEKS)
    concepts = Concept.objects.in_bulk(list(codes))
    rows = []
    for code in codes:
        now = daily(subject_id, code, start, today)
        if not now or code not in concepts:
            continue
        then = daily(subject_id, code, before, start - timedelta(days=1))
        decimals = concepts[code].decimals
        rows.append(
            {
                "concept": concepts[code],
                "code": code,
                "days": len(now),
                "now": round(mean(now.values()), decimals),
                "before": round(mean(then.values()), decimals) if then else None,
                "spark": _weekly_spark({**then, **now}, before),
            }
        )
    return rows


SPARK_W, SPARK_H = 96, 24


def _weekly_spark(days: dict, start) -> dict:
    """The mean of each of the eight weeks as a small line next to the number (DR-14); fewer than five weeks
    with values: dots only, never a scribble."""
    weeks = []
    for i in range(2 * WEEKS):
        first = start + timedelta(days=7 * i)
        values = [v for d, v in days.items() if first <= d < first + timedelta(days=7)]
        if values:
            weeks.append((i, mean(values)))
    if len(weeks) < 2:  # one week is a number, not a course
        return {}
    low, high = min(v for _i, v in weeks), max(v for _i, v in weeks)
    span = (high - low) or 1
    points = [
        (round(4 + i * (SPARK_W - 8) / (2 * WEEKS - 1), 1), round(SPARK_H - 4 - (v - low) / span * (SPARK_H - 8), 1))
        for i, v in weeks
    ]
    return {"line": " ".join(f"{x},{y}" for x, y in points) if len(points) >= 5 else "", "dots": points}
