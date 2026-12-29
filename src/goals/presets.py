"""
Ready-made self-experiments (ADR-0062, ADR-0068): a change many people
wonder about, with the values that would show it. The person decides whether
to try it; kindly then compares only her own days (ADR-0055).

Each one belongs to one or more modules (offered when one of them is on) and
to one or more goals ("sleep better", "calmer" ...), by which the goals page
groups them: the same experiment can serve several goals.
"""

from __future__ import annotations

from dataclasses import dataclass

from django.utils.translation import gettext_lazy as _

HOT_FLUSHES, NIGHT_SWEATS, BOTHER = (
    "kindly:women.hot_flushes",
    "kindly:women.night_sweats",
    "kindly:women.hot_flush_bother",
)
SLEEP = "loinc:93832-4"
STRESS_DAY, STRESS_WATCH, HRV = "kindly:mind.stress_day", "kindly:stress.avg", "kindly:hrv.night_rmssd"
SYSTOLIC, DIASTOLIC, RESTING = "loinc:8480-6", "loinc:8462-4", "loinc:40443-4"
WEIGHT = "loinc:29463-7"
EFFICIENCY, QUALITY, LATENCY = "kindly:sleepdiary.efficiency", "kindly:sleepdiary.quality", "kindly:sleepdiary.latency"
NOCTURIA = "kindly:men.nocturia"

GOALS = {
    "sleep": _("Sleep better"),
    "calm": _("Become calmer"),
    "pressure": _("Blood pressure"),
    "weight": _("Weight"),
    "complaints": _("Fewer complaints"),
}


@dataclass(frozen=True)
class Preset:
    key: str
    title: object
    change: object
    outcomes: tuple
    modules: tuple  # offered when one of them is on
    goals: tuple
    days: int = 14
    quiet: tuple = ()  # circumstances (core.circumstances) in which it is not offered (ADR-0179)


PRESETS = {
    p.key: p
    for p in (
        Preset(
            "no_alcohol",
            _("No alcohol in the evening"),
            _("Two weeks without wine, beer or other alcohol after 5 pm."),
            (HOT_FLUSHES, NIGHT_SWEATS, BOTHER, SLEEP, SYSTOLIC, EFFICIENCY, HRV),
            ("menopause", "bloodpressure", "sleepcare", "men", "alcohol"),
            ("sleep", "pressure", "complaints"),
        ),
        # Drinking less (Zielgruppen Z2, ADR-0124): four weeks, before and during from the person's own nights.
        Preset(
            "four_weeks_dry",
            _("Four weeks without alcohol"),
            _("Four weeks without beer, wine or other alcohol."),
            (SLEEP, RESTING, HRV, "kindly:alcohol.grams"),
            ("alcohol",),
            ("sleep",),
            days=28,
        ),
        # Smoke-free (Zielgruppen Z8, ADR-0130): four weeks, before and during from the person's own values.
        Preset(
            "smokefree",
            _("Four weeks smoke-free"),
            _("Four weeks without cigarettes, from a day you choose."),
            (RESTING, HRV, SLEEP, "kindly:smoking.craving"),
            ("smokefree",),
            ("sleep",),
            days=28,
        ),
        Preset(
            "no_coffee",
            _("No coffee after noon"),
            _("Coffee, black tea and cola only in the morning."),
            (HOT_FLUSHES, NIGHT_SWEATS, BOTHER, SLEEP, LATENCY, EFFICIENCY),
            ("menopause", "sleepcare"),
            ("sleep", "complaints"),
        ),
        Preset(
            "no_spicy",
            _("No spicy food"),
            _("No chilli, pepper or hot sauces for two weeks."),
            (HOT_FLUSHES, NIGHT_SWEATS, BOTHER),
            ("menopause",),
            ("complaints",),
        ),
        Preset(
            "cool_bedroom",
            _("A cooler bedroom"),
            _("Bedroom at about 16 to 18 °C, a lighter blanket, the window open a crack."),
            (NIGHT_SWEATS, SLEEP, BOTHER, EFFICIENCY),
            ("menopause", "sleepcare"),
            ("sleep", "complaints"),
        ),
        # Stress and mindfulness (ADR-0066): four weeks, because effects of a
        # daily practice build up over weeks.
        Preset(
            "mindful",
            _("Ten minutes of mindfulness a day"),
            _("Every day one of the exercises, about ten minutes, at a fixed time."),
            (STRESS_DAY, SLEEP, HRV, STRESS_WATCH, SYSTOLIC),
            ("stress", "mindfulness", "bloodpressure"),
            ("calm", "pressure"),
            days=28,
        ),
        Preset(
            "no_screens",
            _("No phone in the last hour before bed"),
            _("Phone and laptop away an hour before going to bed."),
            (STRESS_DAY, SLEEP, HRV, LATENCY),
            ("stress", "sleepcare"),
            ("sleep", "calm"),
        ),
        Preset(
            "walk",
            _("A walk outside every day"),
            _("At least twenty minutes outside, at any pace."),
            (STRESS_DAY, SLEEP, STRESS_WATCH, SYSTOLIC, WEIGHT),
            ("stress", "bloodpressure", "men", "nutrition"),
            ("calm", "pressure", "weight"),
            days=21,
            quiet=("ill", "pacing"),  # "every day" is the wrong promise while ill or dividing one's energy
        ),
        # Blood pressure (ADR-0068): changes the guidelines name first; three to
        # four weeks, as the pressure reacts slowly.
        Preset(
            "less_salt",
            _("Less salt"),
            _("No added salt at the table, few ready meals, sausage and cheese; bread and sauces count too."),
            (SYSTOLIC, DIASTOLIC, WEIGHT),
            ("bloodpressure",),
            ("pressure",),
            days=28,
        ),
        Preset(
            "two_dry_days",
            _("Two days a week without alcohol"),
            _("At least two days in a row without any alcohol, every week."),
            (SYSTOLIC, DIASTOLIC, RESTING, SLEEP, WEIGHT),
            ("bloodpressure", "men", "nutrition", "alcohol"),
            ("pressure", "weight"),
            days=28,
        ),
        # Sleeping better (ADR-0068): parts of the treatment of insomnia (CBT-I)
        # that one can try alone.
        Preset(
            "fixed_wake",
            _("The same time to get up every day"),
            _("Get up at the same time every day, weekends included, even after a bad night."),
            (EFFICIENCY, LATENCY, QUALITY, SLEEP),
            ("sleepcare",),
            ("sleep",),
            days=21,
            quiet=("ill", "shifts", "postpartum"),  # the time to get up is not the person's to choose then
        ),
        Preset(
            "bed_for_sleep",
            _("The bed only for sleeping"),
            _(
                "No phone, films or brooding in bed; if you lie awake "
                "for more than about twenty minutes, get up and do "
                "something calm until you are tired."
            ),
            (EFFICIENCY, LATENCY, QUALITY),
            ("sleepcare",),
            ("sleep",),
            days=21,
        ),
        # Men's health (ADR-0068).
        Preset(
            "evening_drinks",
            _("Little to drink in the two hours before bed"),
            _("Drink enough during the day, but little in the last two hours before going to bed."),
            (NOCTURIA, SLEEP, EFFICIENCY),
            ("men",),
            ("sleep", "complaints"),
        ),
    )
}


def offered(on: set) -> list[Preset]:
    """What is offered with these modules, without what does not suit the person's circumstances now (the person of
    the request, ``core.rls``; without one, everything)."""
    from core import circumstances
    from core.rls import current_subject_id

    subject_id = current_subject_id()
    now = circumstances.of(subject_id) if subject_id else frozenset()
    return [p for p in PRESETS.values() if set(p.modules) & on and not set(p.quiet) & now]


def for_module(on: set, module: str) -> list[Preset]:
    """The experiments of one module, for its own page."""
    return [p for p in offered(on) if module in p.modules]


def by_goal(on: set) -> list[dict]:
    """The offered experiments, grouped by goal (one may serve several)."""
    found = offered(on)
    return [
        {"key": key, "title": title, "presets": [p for p in found if key in p.goals]}
        for key, title in GOALS.items()
        if any(key in p.goals for p in found)
    ]
