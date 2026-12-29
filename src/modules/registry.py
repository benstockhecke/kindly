"""
Modules and packages (ADR-0058). Everything beyond the core can be switched
on and off per person; packages are combinable starting points ("depression",
"women's health" ...), never cages: after choosing one, each module can be
changed alone.

Switching a module off hides its pages, widgets and reminders; the data
stays. An area of sharing whose modules are all off is paused in the
person's shares (``Share.paused_domains``): the other side no longer sees it
and is told what was shared and that the person switched it off.

The core is always there: today, own values, calendar, documents, address
book, sharing, reminders.
"""

from __future__ import annotations

from django.conf import settings
from django.utils.translation import gettext_lazy as _

from core.modules import (  # noqa: F401 - the list itself lives in core (ADR-0098)
    ANY,
    AREAS,
    DEFAULT,
    GROUPS,
    MODULES,
    PACKAGES,
    SHARE_AREAS,
    Area,
    Group,
    Module,
    Package,
    add,
    closure,
    owners,
)

# A new account sees at most six topics when it chooses (MD-01, Zielgruppen Z0.1); the rest is folded under
# "More topics". The order follows the beta's target groups (docs/auftrag-zielgruppen-2026-12-08.md,
# section 4.5); a topic that does not exist yet or is switched off by the operator is skipped.
FEATURED_MAX = 6
# HIT-6, MIDAS and ASRS come with their topics, but only behind the operator switch (ADR-0134).
_QUESTIONNAIRES = ("questionnaires",) if getattr(settings, "KINDLY_LICENSED_QUESTIONNAIRES", False) else ()
FEATURED = (
    "sleep",
    "menopause",
    "fitness",
    "alcohol",
    "headache",
    "energy",
    "stress",
    "pain",
    "sleepcare",
    "depression",
)


from core.modules import offered_packages  # noqa: E402,F401 - kept in core (asked for by accounts)


def featured(also: str | None = None) -> list[str]:
    """The topics shown first to a new account: at most FEATURED_MAX, never "start" (always there). ``also``:
    a topic the person came for (``/start/<topic>/``), always among them."""
    from django.conf import settings

    offered = offered_packages()
    order = [k for k in (settings.KINDLY_FEATURED_THEMES or FEATURED) if k in offered and k != "start"]
    shown = list(dict.fromkeys(order))[:FEATURED_MAX]
    if also and also in offered and also != "start" and also not in shown:
        shown = [also, *shown][:FEATURED_MAX]
    return shown


# The packages, their groups and the areas of the modules page. The modules
# themselves are registered by their apps (<app>/blocks.py).

add(
    GROUPS,
    *(
        Group("mind", _("Mind and feelings"), "smile"),
        Group("heart", _("Heart and metabolism"), "heart-pulse"),
        Group("body", _("Back, joints and pain"), "bandage"),
        Group("sleep", _("Sleep and recovery"), "moon"),
        Group("phases", _("Phases of life"), "flower-2"),
        Group("care", _("Prevention and treatment"), "stethoscope"),
        Group("active", _("Active and curious"), "dumbbell"),
        Group("habits", _("Habits"), "wine"),
    ),
)


add(
    AREAS,
    *(
        Area("psyche", _("Psyche"), "smile"),
        Area("body", _("Body and pain"), "heart-pulse"),
        Area("heart", _("Heart and circulation"), "heart-pulse"),
        Area("women", _("Women's health"), "flower-2"),
        Area("men", _("Men's health"), "user"),
        Area("medication", _("Medication and treatment"), "pill"),
        Area("activity", _("Sleep, training, nutrition"), "dumbbell"),
        Area("consumption", _("Alcohol and tobacco"), "wine"),
        Area("organise", _("Organise and prepare"), "notebook-pen"),
        Area("insight", _("Evaluate"), "chart-spline"),
    ),
)

add(
    PACKAGES,
    *(
        Package(
            "start",
            _("Getting started"),
            _("A diary for how you feel, your plan for the week, your papers."),
            "house",
            ("diary", "visit", "emergency"),
            _("for everybody"),
        ),
        # Mind and feelings
        # Names and texts without diseases or treatment (test of 2026-12-07, R-05, R-09; ADR-0106)
        Package(
            "depression",
            _("Mood and drive"),
            _("Diary, plan small activities, a questionnaire to take to appointments, your own emergency plan."),
            "sunrise",
            ("diary", "activities", "questionnaires", "early", "crisis", "plan"),
            _("for low mood and little drive, also alongside therapy"),
            "mind",
        ),
        Package(
            "tension",
            _("Tension and strong feelings"),
            _("Tension, skills, breathing, weekly card, urges in the look back, crisis plan."),
            "waves",
            ("diary", "skills", "crisis", "early", "plan"),
            _("for strong feelings and skills training"),
            "mind",
        ),
        Package(
            "stress",
            _("Stress and balance"),
            _(
                "How stressed you feel and where it comes from, short exercises, "
                "sleep and the watch's stress measure, and self-experiments to find "
                "what helps you."
            ),
            "gauge",
            ("diary", "stress", "mindfulness", "sleep", "goals"),
            _("for stress in everyday life and to find calm"),
            "mind",
        ),
        # Heart and metabolism
        Package(
            "bloodpressure",
            _("Blood pressure in view"),
            _(
                "A measuring week as the guidelines advise, the average, "
                "self-experiments like less salt or two days without alcohol, the "
                "report for your doctor."
            ),
            "square-activity",
            ("bloodpressure", "goals", "visit"),
            _("to keep an eye on your blood pressure"),
            "heart",
        ),
        # Zielgruppen Z11 (ADR-0133): only with KINDLY_GLUCOSE.
        Package(
            "glucose",
            _("Glucose in view"),
            _(
                "Your glucose from the sensor next to sleep, training and meals, the "
                "time in your own target range, a report for diabetology."
            ),
            "droplets",
            ("glucose", "sleep", "training", "nutrition", "visit"),
            _("with a glucose sensor (Dexcom, FreeStyle Libre)"),
            "heart",
        ),
        # Weight and nutrition, split into three situations (request, 2026-12-05.
        Package(
            "weight",
            _("Losing weight"),
            _("Meals and energy balance, a weight goal with a realistic pace, movement, self-experiments."),
            "scale",
            ("nutrition", "goals", "training"),
            _("for losing weight"),
            "heart",
        ),
        Package(
            "underweight",
            _("Gaining weight"),
            _("Meals and energy balance, a weight goal to gain steadily, the report for your doctor."),
            "trending-up",
            ("nutrition", "goals", "visit"),
            _("for gaining weight"),
            "heart",
        ),
        Package(
            "eating",
            _("Eating mindfully"),
            _("Meals and nutrients from your food diary, without a weight goal."),
            "apple",
            ("nutrition",),
            _("for eating more consciously"),
            "heart",
        ),
        # Back, joints and pain
        # Zielgruppen Z3 (ADR-0125)
        Package(
            "headache",
            _("Headaches"),
            _(
                "A diary per attack, acute medication and how it worked, the days with "
                "acute medication per month, a report for neurology."
            ),
            "zap",
            ("headache", "pain", "meds", "diary", "visit", *_QUESTIONNAIRES),
            _("for headaches and migraine"),
            "body",
        ),
        # Zielgruppen Z9 (ADR-0131)
        Package(
            "shiftwork",
            _("Shift work"),
            _(
                "Your shift plan from a rotation or your calendar, sleep and daylight per "
                "kind of shift, the analyses with the shift in mind."
            ),
            "calendar-clock",
            ("shifts", "sleep", "analysis", "visit"),
            _("for people working shifts"),
            "sleep",
        ),
        # Zielgruppen Z7 (ADR-0129): a name in everyday words.
        Package(
            "energy",
            _("Dividing your energy"),
            _(
                "Daily strain next to your energy with one tap a day, an own heart "
                "rate limit, the days after big strain, a report for your GP."
            ),
            "battery-medium",
            ("energy", "diary", "visit"),
            _("when your energy is scarce"),
            "body",
        ),
        Package(
            "pain",
            _("Pain diary"),
            _("Pain diary, medications as needed, report for the doctor."),
            "bone",
            ("diary", "pain", "meds", "visit"),
            _("for back pain, headaches and other pain"),
            "body",
        ),
        # Sleep and recovery
        Package(
            "sleepcare",
            _("Sleeping better"),
            _("A sleep diary, proven sleep habits to try, self-experiments, the nights from your watch."),
            "bed",
            ("sleepcare", "sleep", "goals"),
            _("for trouble falling or staying asleep"),
            "sleep",
        ),
        Package(
            "sleep",
            _("CPAP data"),
            _("Nights from watch and CPAP and the usage report for the sleep lab."),
            "bed-double",
            ("sleep", "cpap", "visit"),
            _("for people who use a CPAP device"),
            "sleep",
        ),
        # Phases of life; menopause has its own package: one package per life
        # situation, none named like a module of another package.
        Package(
            "women",
            _("Cycle and pregnancy"),
            _("Period and symptoms, wish for a child, pregnancy and the time after the birth, with the EPDS."),
            "flower-2",
            ("cycle", "fertility", "pregnancy", "postpartum", "questionnaires"),
            _("for your cycle, a wish for a child, pregnancy"),
            "phases",
        ),
        Package(
            "menopause",
            _("Menopause"),
            _(
                "Hot flushes and night sweats with your sleep, strength training, blood "
                "pressure and cholesterol, MRS and PHQ-9, self-experiments, the report for "
                "your gynaecologist."
            ),
            "thermometer-sun",
            ("menopause", "questionnaires", "sleep", "training", "lab", "goals", "visit"),
            _("for the years around the last period"),
            "phases",
        ),
        Package(
            "men",
            _("Men's health 40+"),
            _(
                "Getting up at night, prostate and erection noted for yourself, with sleep "
                "and training, the check-ups for men, the report for your doctor."
            ),
            "mars",
            ("men", "sexuality", "checkups", "sleep", "training", "goals", "visit"),
            _("for men from about forty"),
            "phases",
        ),
        # Prevention and treatment
        Package(
            "checkups",
            _("Check-ups"),
            _("Which check-ups are due at your age, when you last went, into your calendar."),
            "calendar-check",
            ("checkups", "visit"),
            _("for everybody from about 35"),
            "care",
        ),
        Package(
            "chronic",
            _("Medications and appointments"),
            _("Medications with reminders, measuring tasks, laboratory values, report for the doctor, emergency card."),
            "pill-bottle",
            ("meds", "plan", "lab", "visit", "emergency"),
            _("for regular medication and doctor's appointments"),
            "care",
        ),
        Package(
            "support",
            _("Getting support"),
            _(
                "Tasks and suggestions from your appointments, medications, the report "
                "for appointments, the emergency card; share what helps the people "
                "who accompany you."
            ),
            "hand-helping",
            ("plan", "meds", "visit", "emergency"),
            _("when relatives or professionals accompany you"),
            "care",
        ),
        # Active and curious
        Package(
            "fitness",
            _("Training and fitness"),
            _("Trainings, training load, goals."),
            "bike",
            ("training", "goals", "analysis"),
            _("for sport and fitness"),
            "active",
        ),
        # Zielgruppen Z6 (ADR-0128): a name in everyday words, no diagnosis.
        Package(
            "adhd",
            _("Everyday life and focus"),
            _(
                "Your day from calendar and tasks on one page, medication times "
                "next to sleep, pulse and mood, a report for your appointment."
            ),
            "list-todo",
            ("focus", "meds", "plan", "diary", "visit", *_QUESTIONNAIRES),
            _("for keeping the day in view"),
            "mind",
        ),
        # Habits (Zielgruppen Z2, ADR-0124): calm, without moral.
        Package(
            "alcohol",
            _("Drinking less"),
            _(
                "Drinks in standard glasses, your nights next to them, the "
                "self-experiment “four weeks without”, a report for counselling."
            ),
            "glass-water",
            ("alcohol", "sleep", "goals", "visit"),
            _("for drinking less, without pressure"),
            "habits",
        ),
        Package(
            "smokefree",
            _("Stopping smoking"),
            _(
                "Your stop date, cravings in a short entry, resting heart rate, HRV and "
                "sleep before and since, a self-experiment."
            ),
            "cigarette-off",
            ("smokefree", "sleep", "goals", "visit"),
            _("for a life without smoking"),
            "habits",
        ),
        # Zielgruppen Z10 (ADR-0132): only with KINDLY_RECOVERY and a share with addiction counselling.
        Package(
            "recovery",
            _("Recovery with counselling"),
            _("Use and cravings in a short entry, your plan for risky moments, drinks, a report for your counselling."),
            "sprout",
            ("recovery", "alcohol", "diary", "visit"),
            _("together with your counselling service"),
            "habits",
        ),
        Package(
            "insight",
            _("Data and analyses"),
            _("All analyses, goals and self-experiments."),
            "telescope",
            ("analysis", "goals", "sleep", "training"),
            _("for those who like to dig"),
            "active",
        ),
    ),
)


def _defined_themes() -> None:
    """Themes defined by a file (ADR-0143, core.definitions)."""
    from core.definitions import of_type

    add(
        PACKAGES,
        *(
            Package(
                d.key,
                d.text("name"),
                d.text("description"),
                d.data["icon"],
                tuple(d.data["modules"]),
                d.text("for_whom"),
                d.data.get("group", ""),
                version=d.version,
                source="definition",
                medical=d.data.get("medical", "no"),
                certificate=d.data.get("certificate", ""),
                presets=tuple(
                    (block, name, tuple(values))
                    for block, settings in d.data.get("presets", {}).items()
                    for name, values in settings.items()
                ),
            )
            for d in of_type("theme")
        ),
    )


_defined_themes()
