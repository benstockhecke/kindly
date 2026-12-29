"""
The feature catalogue (ADR-0017): daily quantities the engine analyses.

* Every quantity of the health catalogue becomes a feature ``obs:<code>``:
  per day the value of the most reliable kind of source (as on the pages,
  ADR-0015); if that source has several values on the day, they are added
  up for amounts (training minutes, volume, sets, distance) and averaged
  otherwise. Two sources of the same training are therefore never counted
  twice.
* Derived features (``derived:…``) are registered functions; they run in
  the order of registration and may use the features computed before them.
  Times of day are in the local time of the measurement (its zone, else the
  application's).

Each feature has a *family* (its area, for the pages and for sharing). Which
pairs the discovery tests follows from what the values are, not from the
family (pairs.py, ADR-0165).

Raise ``CONCEPT_VERSION`` or a derived feature's version whenever what it
produces changes.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from django.utils.translation import gettext_lazy as _

from health.series import ADDITIVE  # noqa: F401 - the amounts that are added up per day

CONCEPT_VERSION = 3  # 2: a night's CPAP values count for the day of waking up; 3: windows of devices (ADR-0165)
TRAINING = "kindly:episode.training"


# Values that a source files under the evening of a night (ResMed's "therapy
# day") count for the day of waking up, like the watch's nights: otherwise
# the same night would look like "one day later".
EVENING_MAPPERS = ("resmed/daily@",)
# Summaries of a day that grow while the day runs (steps, calories, minutes,
# stress, what was eaten, ...): today's are left out until the day is over, otherwise the
# last day of every chart drops and pulls the trend down.
RUNNING_DAY_MAPPERS = (
    "garmin/daily_summaries@",
    "garmin/hydration@",
    "fddb/diary@",
    "yazio/diary@",
    "polar/activities@",
    "polar/cardio_load@",
    "habitify/habits@",
    "todoist/",
    "clickup/",
)


def running(observation, today) -> bool:
    """Part of a day that is still running (test of 2026-12-07, AN-09): from a source's summary of the day,
    which grows while the day runs. A finished training or a diary entry is complete and counts."""
    return observation["day"] >= today and (observation.get("mapper") or "").startswith(RUNNING_DAY_MAPPERS)


# Families measured over a night (their day is the day of waking up); the
# result pages say "in the same night", "the next day" accordingly.
NIGHT_FAMILIES = {"sleep", "sleep_timing", "breathing"}
NIGHT_CODES = {"obs:kindly:hrv.night_rmssd"}

# Connections that come from how the values are computed or measured, not
# from the person's life (docs/quellen/garmin-begriffe.md, "Erwartbare
# Zusammenhänge"): shown apart as "expected", with the reason. A rule names
# families or feature codes on both sides and the delays (days) it holds
# for; ``ordered``: only when the first side is measured that many days
# before the second (otherwise both ways round).


@dataclass(frozen=True)
class Constructed:
    first: frozenset
    second: frozenset
    lags: tuple
    why: object
    ordered: bool = False

    def matches(self, x, y, lag: int) -> bool:
        def on(side, feature):
            return feature is not None and (feature.family in side or feature.code in side)

        if lag not in self.lags:
            return False
        return (on(self.first, x) and on(self.second, y)) or (
            not self.ordered and on(self.first, y) and on(self.second, x)
        )


GARMIN_NIGHT = frozenset({"sleep", "sleep_timing", "vitals", "obs:kindly:hrv.night_rmssd"})
# Values Garmin computes from the wrist pulse of the day (not of the night).
DAY_PULSE = frozenset(
    {
        "stress_garmin_awake",
        "body_battery",
        *(
            f"obs:kindly:{key}"
            for key in (
                "stress.avg",
                "stress.max",
                "stress.rest_minutes",
                "stress.low_minutes",
                "stress.medium_minutes",
                "stress.high_minutes",
                "stress.activity_minutes",
                "energy.active",
                "energy.total",
                "activity.moderate_minutes",
                "activity.vigorous_minutes",
                "hr.day_min",
                "hr.day_max",
                "respiration.avg",
                "respiration.min",
                "respiration.max",
                "spo2.avg",
                "spo2.min",
                "training.avg_hr",
                "training.max_hr",
                "training.energy",
                "training.load",
                "training.aerobic_te",
                "training.anaerobic_te",
                "training.body_battery_change",
                *(f"training.hr_zone{z}" for z in range(1, 6)),
            )
        ),
    }
)
STRESS_DAY = frozenset(
    f"obs:kindly:stress.{key}"
    for key in ("avg", "max", "rest_minutes", "low_minutes", "medium_minutes", "high_minutes")
)
CPAP_EVENTS = frozenset(f"obs:kindly:cpap.events_{k}" for k in ("obstructive", "central", "hypopnea", "unclassified"))
CONSTRUCTED = (
    # ADR-0161: the AHI is these events per hour with the mask; the median leak and its 95th percentile one curve
    Constructed(
        CPAP_EVENTS,
        frozenset({"obs:kindly:cpap.ahi", "obs:kindly:cpap.oai", "obs:kindly:cpap.cai"}),
        (0,),
        _("The device computes the AHI from these events: they are counted in it."),
    ),
    Constructed(
        frozenset({"obs:kindly:cpap.leak_median", "obs:kindly:cpap.leak_large"}),
        frozenset({"obs:kindly:cpap.leak95"}),
        (0,),
        _("Both come from the same leak curve of the night."),
    ),
    Constructed(
        frozenset({"body_battery"}),
        frozenset({"stress_garmin", "stress_garmin_awake", "sleep", "sleep_timing", "activity", "training", "vitals"}),
        (0, 1),
        _(
            "Garmin computes Body Battery from HRV, its stress score, sleep and activity, and carries the "
            "level over into the next day."
        ),
    ),
    Constructed(
        frozenset({"stress_garmin"}),
        frozenset({"sleep", "vitals"}),
        (0,),
        _(
            "Garmin's stress score comes from the HRV of the same pulse signal; its day contains the sleep "
            "after midnight, and the sleep score contains the stress during sleep."
        ),
    ),
    Constructed(
        STRESS_DAY,
        GARMIN_NIGHT,
        (1,),
        _("Garmin's stress day contains the sleep before midnight, that is the beginning of the night after it."),
        ordered=True,
    ),
    Constructed(
        DAY_PULSE,
        DAY_PULSE,
        (0,),
        _(
            "Both come from the wrist pulse of the same day: Garmin computes calories, intensity minutes, "
            "pulse zones, breathing and the stress score from it, and the stress score stays raised for hours "
            "after exercise. A higher pulse raises them together."
        ),
    ),
    Constructed(
        frozenset({"activity", "training"}),
        frozenset({"stress_garmin", "stress_garmin_awake"}),
        (0,),
        _(
            "Movement raises the pulse, and Garmin counts the raised pulse after exercise as stress for hours; "
            "during exercise it does not measure stress at all."
        ),
    ),
    Constructed(
        frozenset({"sleep"}),
        frozenset({"sleep_timing", "vitals"}),
        (0,),
        _("Garmin estimates sleep, its stages and times from pulse, HRV, breathing and movement of the same night."),
    ),
    Constructed(
        frozenset({"training"}),
        frozenset({"activity"}),
        (0,),
        _("A training counts towards the day's activity (steps, calories, intensity minutes)."),
    ),
    Constructed(
        frozenset({"activity", "training"}),
        frozenset({"vitals"}),
        (0,),
        _(
            "Intensity minutes and the day's highest pulse come from the pulse during movement; intensity "
            "minutes are measured against the resting pulse."
        ),
    ),
    # request, 2026-12-08: "a stressful day, a stressful night" is no finding: Garmin's stress score and the pulse
    # at night come from the same wrist signal, and a raised level carries over into the night.
    Constructed(
        STRESS_DAY | frozenset({"stress_garmin", "stress_garmin_awake"}),
        frozenset({"obs:kindly:sleep.stress", "obs:kindly:sleep.hr_avg", "obs:kindly:hrv.night_rmssd", "vitals"}),
        (0, 1),
        _(
            "Garmin's stress score by day and the stress, pulse and HRV at night come from the same wrist "
            "pulse; a raised level carries over into the night."
        ),
    ),
    # Zielgruppen Z2 (ADR-0124): well known from physiology, so expected, not a finding about the person.
    Constructed(
        frozenset({"obs:kindly:alcohol.grams", "obs:kindly:alcohol.drinks", "obs:kindly:nutrition.alcohol"}),
        GARMIN_NIGHT | frozenset({"breathing"}),
        (1,),
        _(
            "Alcohol in the evening raises the pulse in the night after and lowers HRV and the quality of "
            "sleep; this is well known, so it is no finding about you."
        ),
        ordered=True,
    ),
    Constructed(
        frozenset({"obs:kindly:sleep.need", "obs:kindly:sleep.need_baseline"}),
        frozenset({"activity", "training", "vitals", "sleep_timing", "stress_garmin"}),
        (0, 1),
        _("Garmin adapts the sleep need to activity, naps, the last nights' sleep and HRV."),
    ),
)


# Values that move in step (request, 2026-12-09: "Strecke und Schritte dürften quasi linear zusammenhängen ...
# Logisch lineare Zusammenhänge sollten kombiniert werden"): one finding, not one per value. The discovery finds
# them in the person's own data (methods.TWIN_R); these are known for results stored before that.
KNOWN_TWINS = (
    ("obs:loinc:41950-7", "obs:kindly:activity.distance"),
    ("obs:kindly:alcohol.grams", "obs:kindly:alcohol.drinks"),
)
# Names that are plural in German and English ("Schritte waren", not "Schritte war"; request, 2026-12-09.
PLURAL = frozenset(
    {
        "obs:loinc:41950-7",
        "obs:kindly:activity.floors",
        "obs:kindly:training.sets",
        "obs:kindly:smoking.cigarettes",
        "obs:kindly:headache.attacks",
        "obs:kindly:tasks.done",
        "obs:kindly:tasks.open",
        "obs:kindly:tasks.overdue",
        "obs:kindly:habits.due",
        "obs:kindly:habits.kept",
        "obs:kindly:women.hot_flushes",
        "obs:kindly:sleep.cycles",
        "obs:kindly:sleep.nap",
        "obs:kindly:alcohol.drinks",
        "obs:kindly:mind.activities_planned",
        "obs:kindly:mind.activities_done",
        "obs:kindly:mind.skills_used",
        "obs:kindly:activity.moderate_minutes",
        "obs:kindly:activity.vigorous_minutes",
        "obs:kindly:body.stomach",
        "obs:kindly:cpap.ahi",
        "obs:kindly:cpap.oai",
        "obs:kindly:cpap.cai",
        *sorted(CPAP_EVENTS),
    }
)
# Scores computed from other values (request, 2026-12-09: "die Schlafbewertung abhängig von dem HRV in der Nacht"):
# a finding on the score next to one on what it is computed from, with the same value on the other side, is shown
# as one, the score named as following along. Codes or families of what goes in.
GARMIN_SLEEP_PARTS = frozenset(
    {
        "obs:loinc:93832-4",
        "obs:kindly:sleep.deep",
        "obs:kindly:sleep.light",
        "obs:kindly:sleep.rem",
        "obs:kindly:sleep.awake",
        "obs:kindly:sleep.awake_count",
        "obs:kindly:sleep.stress",
        "obs:kindly:hrv.night_rmssd",
        "obs:kindly:sleep.hr_avg",
    }
)
POLAR_NIGHT_PARTS = frozenset(
    {"obs:kindly:hrv.night_rmssd", "obs:kindly:sleep.hr_avg", "obs:kindly:sleep.respiration_avg", "obs:loinc:40443-4"}
)
COMPOSITES = {
    "obs:kindly:sleep.score": (
        GARMIN_SLEEP_PARTS,
        _(
            "Garmin computes the sleep rating from the sleep's length and "
            "stages, the time awake and the stress during sleep, which comes "
            "from the HRV."
        ),
    ),
    "obs:kindly:polar.sleep_score": (
        GARMIN_SLEEP_PARTS | {"obs:kindly:polar.continuity"},
        _("Polar computes the sleep rating from the sleep's length, stages and how undisturbed it was."),
    ),
    "obs:kindly:polar.ans_charge": (
        POLAR_NIGHT_PARTS,
        _("Polar computes the recovery of the nervous system from the HRV, pulse and breathing of the night."),
    ),
    "obs:kindly:polar.recharge_status": (
        POLAR_NIGHT_PARTS | {"obs:kindly:polar.ans_charge", "obs:kindly:polar.sleep_charge"},
        _("Polar computes the overnight recovery from the recovery of the nervous system and the sleep."),
    ),
    "obs:kindly:hrv.weekly_avg": (
        frozenset({"obs:kindly:hrv.night_rmssd"}),
        _("It is the average of the HRV of the last 7 nights."),
    ),
    "obs:kindly:energy.total": (
        frozenset({"obs:kindly:energy.active", "obs:kindly:energy.resting"}),
        _("It is the energy burned at rest plus by movement."),
    ),
    "obs:kindly:sleepdiary.efficiency": (
        frozenset({"obs:kindly:sleepdiary.asleep", "obs:kindly:sleepdiary.in_bed"}),
        _("It is the time asleep divided by the time in bed."),
    ),
    "obs:kindly:q.mrs": (
        frozenset({"obs:kindly:q.mrs_somatic", "obs:kindly:q.mrs_psychological", "obs:kindly:q.mrs_urogenital"}),
        _("It is the sum of the three parts."),
    ),
    **{
        f"obs:kindly:body_battery.{key}": (
            frozenset({"obs:kindly:hrv.night_rmssd", "stress_garmin", "sleep"}),
            _("Garmin computes Body Battery from HRV, its stress score and sleep."),
        )
        for key in ("max", "min", "charged", "drained")
    },
}


# Therapy values (ADR-0071): connections with them are hypotheses that a
# person could take as advice against the therapy ("the mask lowers my
# HRV"). They are computed only within the therapy phase (from its first
# night; before it the share of sleep with the mask was 0 % by definition,
# and every slow change of the body would line up with the start), never
# shown on the start page and always with a fixed hint.
THERAPY_MARKERS = ("cpap",)


def therapy(code: str) -> bool:
    return any(marker in code for marker in THERAPY_MARKERS)


# Counters (a saw tooth by construction): no patterns over time on them.
COUNTERS = frozenset({"derived:days_since_training"})
# Categories coded as numbers (Zielgruppen Z9: the kind of shift): context for patterns in time, never a value
# that is paired or searched for patterns itself.
CATEGORIES = frozenset({"obs:kindly:shift.kind"})
# Times of day as minutes from midnight: shown as a clock time (6:43).
CLOCK_TIMES = frozenset({"derived:sleep_onset", "derived:sleep_wake"})


def clock(minutes: float) -> str:
    """403 -> "6:43", -30 -> "23:30" (minutes from midnight, before it negative)."""
    total = round(minutes) % 1440
    return f"{total // 60}:{total % 60:02d}"


# Connections that follow from everyday life, not from the person's own
# body (request, 2026-12-05: "Am Trainingstag mehr getrunken ist trivial"):
# shown apart as "obvious", with the reason. What differs from person to
# person (alcohol and the night, for instance) stays a finding.
INTAKE = frozenset(
    {
        "obs:kindly:hydration.intake",
        "obs:kindly:nutrition.energy",
        "obs:kindly:nutrition.carbs",
        "obs:kindly:nutrition.fat",
        "obs:kindly:nutrition.protein",
        "obs:kindly:nutrition.sugar",
        "obs:kindly:nutrition.salt",
    }
)
MOVING = frozenset({"activity", "training"})
WEIGHT = frozenset({"obs:loinc:29463-7"})
MOVING_WHY = _("Whoever moves more sweats more and uses more energy, and so drinks and eats more.")
OBVIOUS = (
    # request, 2026-12-09: the mask is on only while one sleeps, so a longer night gives more time with the mask
    Constructed(
        frozenset({"obs:kindly:cpap.usage"}),
        frozenset({"obs:loinc:93832-4", "obs:kindly:sleep.light", "obs:kindly:sleep.deep", "obs:kindly:sleep.rem"}),
        (0,),
        _("The mask is on only while you sleep: a longer night gives more time with the mask."),
    ),
    Constructed(MOVING, INTAKE, (0,), MOVING_WHY),
    Constructed(MOVING, INTAKE, (1,), MOVING_WHY, ordered=True),
    Constructed(
        INTAKE,
        WEIGHT,
        (0, 1),
        _(
            "More food, drink and salt weigh on the scales: what is in the stomach and "
            "the water the body binds with it, not fat."
        ),
        ordered=True,
    ),
)


def obvious(x, y, lag: int):
    """Why X and Y obviously move together in everyday life, or None."""
    for rule in OBVIOUS:
        if rule.matches(x, y, lag):
            return rule.why
    return None


def _input_of(source, target, lag: int) -> bool:
    """``source`` goes into the computation of ``target`` (a derived feature)
    measured ``lag`` days before it."""
    if source is None or target is None or not target.inputs:
        return False
    return (source.family in target.inputs or source.code in target.inputs) and 0 <= lag <= target.window


INPUT = _("One of the two is computed from the other (or from the same measurement).")


def constructed(x, y, lag: int):
    """Why X (``lag`` days before Y) and Y move together by construction, or
    None. ``x``, ``y``: features."""
    if _input_of(x, y, lag) or (lag == 0 and _input_of(y, x, 0)):
        return INPUT
    for rule in CONSTRUCTED:
        if rule.matches(x, y, lag):
            return rule.why
    return None


# Garmin's stress score is a body reaction, not felt stress: a family of its
# own, so that any other stress value in the area "stress" is compared with
# it instead of being left out as "the same thing".
# "Too active to measure" minutes measure movement. Body Battery is a
# composite of its own.
FAMILY_OF_CONCEPT = {
    **{
        f"kindly:stress.{key}": "stress_garmin"
        for key in ("avg", "max", "rest_minutes", "low_minutes", "medium_minutes", "high_minutes")
    },
    "kindly:stress.activity_minutes": "activity",
    **{f"kindly:body_battery.{key}": "body_battery" for key in ("max", "min", "charged", "drained")},
    "kindly:sleep.stress": "stress_garmin",
}

FAMILY_NAMES = {
    "sleep": _("Sleep"),
    "sleep_timing": _("Sleep times"),
    "breathing": _("Breathing (CPAP)"),
    "training": _("Training"),
    "activity": _("Activity"),
    "vitals": _("Heart and circulation"),
    "stress": _("Stress"),
    "stress_garmin": _("Body stress reaction (Garmin)"),
    "stress_garmin_awake": _("Body stress reaction while awake (Garmin, estimate)"),
    "body": _("Body"),
    "nutrition": _("Nutrition"),
    "body_battery": _("Energy reserve (Garmin Body Battery)"),
    "lab": _("Laboratory"),
    "energy_balance": _("Energy balance"),
    # new kinds of data (ADR-0090 to ADR-0094)
    "environment": _("Weather and daylight"),
    "habits": _("Habits"),
    "mind": _("Wellbeing"),
    "consumption": _("Alcohol and tobacco"),  # Zielgruppen Z2, Z8
}


@dataclass(frozen=True)
class Feature:
    code: str
    name: object
    unit: str
    family: str
    domains: tuple
    version: int
    decimals: int = 1
    up: object = None  # words for a higher / lower value, if "higher"/"lower" reads badly
    down: object = None
    inputs: tuple = ()  # derived features: the families or codes they are computed from …
    window: int = 0  # … over this many days before (a 7-day sum: 6)
    recall: int = 0  # a measured value the device or questionnaire averages over this many days before (ADR-0165)
    share: bool = False  # 1 = yes, 0 = no: an average is a share of days, said as "on 3 of 7 days", never "0.4"

    @property
    def night(self) -> bool:
        return self.family in NIGHT_FAMILIES or self.code in NIGHT_CODES


def family_of(concept) -> str:
    """The CPAP's values form a family of their own (its area list starts with
    "sleep", but how the watch measures sleep is a different thing)."""
    if concept.code in FAMILY_OF_CONCEPT:
        return FAMILY_OF_CONCEPT[concept.code]
    domains = list(concept.domains or [])
    if "breathing" in domains:
        return "breathing"
    return domains[0] if domains else concept.code


# Words for weather values (request, 2026-12-08: "sunrise higher" means "later".
LATER, EARLIER, LONGER, SHORTER = _("later"), _("earlier"), _("longer"), _("shorter")
OFTENER, RARER = _("more often"), _("less often")  # events counted a day: hot flushes, attacks (request, 2026-12-09
EVENTS = (
    "kindly:women.hot_flushes",
    "kindly:headache.attacks",
    "kindly:smoking.cigarettes",
    "kindly:sleep.awake_count",
    "kindly:men.nocturia",
)
WORDS = {
    "kindly:weather.sunrise": (LATER, EARLIER),
    "kindly:weather.sunset": (LATER, EARLIER),
    "kindly:weather.daylight": (LONGER, SHORTER),
    "kindly:weather.sunshine": (LONGER, SHORTER),
    "kindly:weather.wind": (_("stronger"), _("weaker")),
    **{code: (OFTENER, RARER) for code in EVENTS},
}
# Weather is no value of the person (request, 2026-12-08: only a possible trigger in a connection, never its outcome,
# never a pattern or trend of its own. The appointments of the calendar likewise (request, 2026-12-14: "Kalendermuster
# sind auch nicht besonders interessant, betrachte die eher wie Wetter"): that Saturday holds the most appointments
# says nothing about the person.
OUTSIDE = frozenset({"environment"})
OUTSIDE_CODES = ("obs:kindly:calendar.",)


def outside(feature) -> bool:
    return feature is not None and (feature.family in OUTSIDE or feature.code.startswith(OUTSIDE_CODES))


# Values the device or the questionnaire already averages or recalls over several days (ADR-0165): two such
# values move together by their inertia alone (review of 2026-12-12: 20-23 % false alarms), so they are not paired.
# Days of the window (a 7-day average: 6).
CONCEPT_WINDOWS = {
    "kindly:hrv.weekly_avg": 6,
    "kindly:polar.strain": 6,  # Polar: load of the last days
    "kindly:polar.tolerance": 27,  # Polar: load capacity from the last weeks
    "kindly:polar.load_ratio": 27,
    "kindly:sleep.need_baseline": 27,  # Garmin's sleep need from the last weeks
    "kindly:q.phq9": 13,  # the last two weeks
    "kindly:q.gad7": 13,
    "kindly:q.selfharm_item": 13,
    "kindly:q.epds": 6,  # the last seven days
    "kindly:q.asrs": 179,  # the last six months
    "kindly:q.hit6": 27,  # the last four weeks
    "kindly:q.midas": 89,  # the last three months
}


def concept_feature(concept) -> Feature:
    from health.units import is_duration

    # a duration is longer or shorter, not higher (e.g. "Nutzungsdauer ... höher")
    up, down = WORDS.get(concept.code) or (
        (LONGER, SHORTER) if is_duration(concept.unit, concept.code) else (None, None)
    )
    return Feature(
        f"obs:{concept.code}",
        concept.name,
        concept.unit,
        family_of(concept),
        tuple(concept.domains or ()),
        CONCEPT_VERSION,
        concept.decimals,
        up,
        down,
        recall=CONCEPT_WINDOWS.get(concept.code, 0),
    )


DERIVED: dict[str, tuple[Feature, object, tuple]] = {}
SLEEP = "kindly:episode.sleep"
CPAP = "kindly:episode.cpap"
DURATION = "obs:kindly:training.duration"
MIN_NIGHT = timedelta(hours=2)  # shorter sleep is a nap, never the night


def derived(
    code,
    name,
    unit,
    family,
    domains,
    version,
    requires,
    decimals=0,
    up=None,
    down=None,
    inputs=(),
    window=0,
    share=False,
):
    """Register a derived feature. ``requires``: the kinds of episode or the
    ``obs:`` features the person needs for it (to offer it on the order
    forms before it exists).
    ``inputs``, ``window``: what it is computed from, over how many days
    before; the analysis does not count a connection with its own inputs."""

    def register(func):
        DERIVED[code] = (
            Feature(
                code,
                name,
                unit,
                family,
                tuple(domains),
                version,
                decimals,
                up,
                down,
                tuple(inputs),
                window,
                share=share,
            ),
            func,
            tuple(requires),
        )
        return func

    return register


def _days(first: date, last: date):
    return (first + timedelta(days=i) for i in range((last - first).days + 1))


def _zone(name):
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

    from django.conf import settings

    try:
        return ZoneInfo(name or settings.TIME_ZONE)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo(settings.TIME_ZONE)


def main_sleep(episodes) -> dict[date, dict]:
    """Per day (the day one wakes up) the night's main sleep: the source the
    person puts first for sleep (``e["prefer"]``, set by ``compute``), then
    the most reliable kind of source, then the longest. Only sleep with a
    start and an end and of at least MIN_NIGHT counts."""
    from health.models import PROVENANCE_ORDER

    nights: dict[date, dict] = {}
    for e in episodes:
        if e["kind_id"] != SLEEP or not e.get("start") or not e.get("end") or e["end"] - e["start"] < MIN_NIGHT:
            continue
        rank = (
            e.get("prefer", 0),
            PROVENANCE_ORDER.index(e["provenance"])
            if e.get("provenance") in PROVENANCE_ORDER
            else len(PROVENANCE_ORDER),
            -(e["end"] - e["start"]).total_seconds(),
        )
        if e["day"] not in nights or rank < nights[e["day"]][0]:
            nights[e["day"]] = (rank, e)
    return {day: e for day, (_rank, e) in nights.items()}


def sleep_periods(episodes) -> tuple[list, list]:
    """Every recorded sleep (naps, too) as local wall-clock (start, end), and
    the days of waking up with a recorded night: the input of the Sleep
    Regularity Index (methods.sleep_regularity)."""
    periods = []
    for e in episodes:
        if e["kind_id"] != SLEEP or not e.get("start") or not e.get("end"):
            continue
        zone = _zone(e.get("tz"))
        periods.append(
            (e["start"].astimezone(zone).replace(tzinfo=None), e["end"].astimezone(zone).replace(tzinfo=None))
        )
    return periods, sorted(main_sleep(episodes))


def _minutes_from_midnight(moment, day: date, zone) -> float:
    """Minutes from the midnight that begins ``day`` (local time): 23:30 the
    evening before is -30, 07:15 is 435."""
    from datetime import datetime

    local = moment.astimezone(zone)
    midnight = datetime(day.year, day.month, day.day, tzinfo=zone)
    return (local - midnight).total_seconds() / 60


@derived(
    "derived:training_day",
    _("Training day (1 = yes, 0 = no)"),
    "",
    "training",
    ["training"],
    1,
    [TRAINING],
    up=_("yes"),
    down=_("no"),
    share=True,
)
def training_day(episodes, observations, values) -> dict[date, float]:
    """1 on days with a training, 0 on the other days between the first and
    the last recorded training (before and after, nothing is known)."""
    days = {e["day"] for e in episodes if e["kind_id"] == TRAINING}
    if not days:
        return {}
    return {day: float(day in days) for day in _days(min(days), max(days))}


@derived(
    "derived:days_since_training",
    _("Days since the last training"),
    "d",
    "training",
    ["training"],
    1,
    [TRAINING],
    inputs=("training",),
)
def days_since_training(episodes, observations, values) -> dict[date, float]:
    """0 on a training day, 1 the day after, and so on (between the first and
    the last recorded training)."""
    days = {e["day"] for e in episodes if e["kind_id"] == TRAINING}
    if not days:
        return {}
    result, since = {}, 0
    for day in _days(min(days), max(days)):
        since = 0 if day in days else since + 1
        result[day] = float(since)
    return result


@derived(
    "derived:training_load_7d",
    _("Training minutes in the last 7 days"),
    "min",
    "training",
    ["training"],
    1,
    [TRAINING],
    inputs=("training", "activity"),
    window=6,
)
def training_load_7d(episodes, observations, values) -> dict[date, float]:
    """Training minutes of the day and the six days before (a day without a
    training counts as 0; the first six days are left out: their week is
    incomplete)."""
    minutes = values.get(DURATION) or {}
    days = {e["day"] for e in episodes if e["kind_id"] == TRAINING}
    if not days:
        return {}
    first, last = min(days), max(days)
    return {
        day: float(sum(minutes.get(day - timedelta(days=i), 0.0) for i in range(7)))
        for day in _days(first + timedelta(days=6), last)
    }


@derived(
    "derived:sleep_onset",
    _("Falling asleep (time of day)"),
    "min",
    "sleep_timing",
    ["sleep"],
    1,
    [SLEEP],
    up=_("later"),
    down=_("earlier"),
)
def sleep_onset(episodes, observations, values) -> dict[date, float]:
    return {day: _minutes_from_midnight(e["start"], day, _zone(e.get("tz"))) for day, e in main_sleep(episodes).items()}


@derived(
    "derived:sleep_wake",
    _("Waking up (time of day)"),
    "min",
    "sleep_timing",
    ["sleep"],
    1,
    [SLEEP],
    up=_("later"),
    down=_("earlier"),
)
def sleep_wake(episodes, observations, values) -> dict[date, float]:
    return {day: _minutes_from_midnight(e["end"], day, _zone(e.get("tz"))) for day, e in main_sleep(episodes).items()}


@derived(
    "derived:sleep_irregularity_7d",
    _("Irregularity of sleep (spread of the sleep midpoint over 7 days)"),
    "min",
    "sleep_timing",
    ["sleep"],
    1,
    [SLEEP],
    inputs=("sleep", "sleep_timing"),
    window=6,
)
def sleep_irregularity_7d(episodes, observations, values) -> dict[date, float]:
    """Standard deviation of the sleep midpoint over the night and the six
    before; at least five of the seven nights must be known."""
    import statistics

    onset, wake = values.get("derived:sleep_onset") or {}, values.get("derived:sleep_wake") or {}
    middle = {day: (onset[day] + wake[day]) / 2 for day in onset if day in wake}
    if not middle:
        return {}
    result = {}
    for day in _days(min(middle), max(middle)):
        week = [middle[d] for d in (day - timedelta(days=i) for i in range(7)) if d in middle]
        if len(week) >= 5:
            result[day] = float(statistics.pstdev(week))
    return result


@derived(
    "derived:cpap_share",
    _("Share of sleep with the CPAP mask on"),
    "%",
    "breathing",
    ["sleep", "breathing"],
    1,
    [SLEEP, CPAP],
    inputs=("sleep", "sleep_timing", "obs:kindly:cpap.usage"),
)
def cpap_share(episodes, observations, values) -> dict[date, float]:
    """Per night: how much of the main sleep (watch) the mask was on, from
    the times of both. Nights without mask between the first and the last
    CPAP night count as 0 %."""
    masks = [e for e in episodes if e["kind_id"] == CPAP and e.get("start") and e.get("end")]
    if not masks:
        return {}
    first, last = min(e["day"] for e in masks), max(e["day"] for e in masks)
    result = {}
    for day, sleep in main_sleep(episodes).items():
        if not first <= day <= last:
            continue
        covered = sum(
            max(0.0, (min(m["end"], sleep["end"]) - max(m["start"], sleep["start"])).total_seconds())
            for m in masks
            if abs((m["day"] - day).days) <= 1
        )
        result[day] = float(min(100.0, 100 * covered / (sleep["end"] - sleep["start"]).total_seconds()))
    return result


@derived(
    "derived:stress_awake",
    _("Body stress reaction while awake (Garmin, estimate)"),
    "{score}",
    "stress_garmin_awake",
    ["stress"],
    1,
    [SLEEP],
    inputs=("stress_garmin", "sleep", "sleep_timing"),
)
def stress_awake(episodes, observations, values) -> dict[date, float]:
    """Garmin's day average includes the sleep after midnight and before the
    next midnight (docs/quellen/garmin-begriffe.md). Without a stress series
    over the day, the part while awake is estimated from the day's measured
    minutes (rest, low, medium, high) and the average stress during each of
    the two nights, weighted by the part of each night within the day.
    Assumes Garmin measures the whole night. At least 2 hours awake."""
    from datetime import datetime

    def daily(code):
        return values.get(f"obs:{code}") or {}

    average = daily("kindly:stress.avg")
    measured = {
        day: sum(daily(f"kindly:stress.{k}_minutes").get(day, 0.0) for k in ("rest", "low", "medium", "high"))
        for day in average
    }
    night_stress = daily("kindly:sleep.stress")
    nights = main_sleep(episodes)
    result = {}
    for day, mean in average.items():
        zone = _zone("")
        midnight = datetime(day.year, day.month, day.day, tzinfo=zone)
        next_midnight = midnight + timedelta(days=1)
        total, minutes = mean * measured[day], measured[day]
        for night_day in (day, day + timedelta(days=1)):
            night = nights.get(night_day)
            if night is None:
                continue
            part = (min(night["end"], next_midnight) - max(night["start"], midnight)).total_seconds() / 60
            if part <= 0:
                continue
            if night_day not in night_stress:
                total = None
                break
            total -= night_stress[night_day] * part
            minutes -= part
        if total is None or minutes < 120:
            continue
        result[day] = float(min(100.0, max(0.0, total / minutes)))
    return result


INTAKE, BURNED = "obs:kindly:nutrition.energy", "obs:kindly:energy.total"


@derived(
    "derived:energy_balance",
    _("Energy balance (intake minus total energy burned)"),
    "kcal",
    "energy_balance",
    ["nutrition", "activity"],
    1,
    [INTAKE, BURNED],
    inputs=("nutrition", "activity", "training", INTAKE, BURNED),
)
def energy_balance(episodes, observations, values) -> dict[date, float]:
    """Per day what was eaten and drunk minus the total energy burned (rest
    and movement), on days with both. Positive: more taken in than burned.
    Both sides are estimates (a diary, the watch); a day with a gap in the
    diary looks like a deficit."""
    intake, burned = values.get(INTAKE) or {}, values.get(BURNED) or {}
    return {day: float(intake[day] - burned[day]) for day in intake if day in burned}


@derived(
    "derived:energy_balance_7d",
    _("Energy balance, average of the last 7 days"),
    "kcal",
    "energy_balance",
    ["nutrition", "activity"],
    1,
    [INTAKE, BURNED],
    inputs=("nutrition", "activity", "training", INTAKE, BURNED),
    window=6,
)
def energy_balance_7d(episodes, observations, values) -> dict[date, float]:
    """The average balance of the day and the six before; at least five of
    the seven days must have both values."""
    daily = values.get("derived:energy_balance") or {}
    if not daily:
        return {}
    result = {}
    for day in _days(min(daily), max(daily)):
        week = [daily[d] for d in (day - timedelta(days=i) for i in range(7)) if d in daily]
        if len(week) >= 5:
            result[day] = float(sum(week) / len(week))
    return result


WEIGHT = "obs:loinc:29463-7"
GAP = "derived:energy_burn_gap"


@derived(
    "derived:energy_burned_weight",
    _("Energy burned according to diary and weight (28 days, estimate)"),
    "kcal",
    "energy_balance",
    ["nutrition", "body"],
    1,
    [INTAKE, WEIGHT],
    inputs=("nutrition", "body", INTAKE, WEIGHT),
    window=27,
)
def energy_burned_weight(episodes, observations, values) -> dict[date, float]:
    """Average intake minus the weight change times 7,700 kcal/kg over the
    28 days up to the day, where the window meets the rules (analysis/
    energy.py). The comparison with the watch is computed alongside."""
    from .energy import series

    found, gaps = series(values.get(INTAKE) or {}, values.get(BURNED) or {}, values.get(WEIGHT) or {})
    if gaps:
        values[GAP] = gaps
    return found


@derived(
    GAP,
    _("Watch's energy burned minus the estimate from diary and weight (28 days)"),
    "kcal",
    "energy_balance",
    ["nutrition", "body", "activity"],
    1,
    [INTAKE, WEIGHT, BURNED],
    inputs=("nutrition", "body", "activity", "training", INTAKE, WEIGHT, BURNED),
    window=27,
)
def energy_burn_gap(episodes, observations, values) -> dict[date, float]:
    """Positive: the watch estimates more than the weight shows (computed
    with the estimate above)."""
    return values.get(GAP) or {}


# --- Computing ------------------------------------------------------------------------------------


def compute(
    observations, episodes, concepts, order: dict | None = None, today: date | None = None
) -> dict[str, dict[date, float]]:
    """All features from plain rows (dicts) of the common model: pure, so it
    is tested without a database. ``concepts``: code -> Concept; ``order``:
    the person's order of the sources per area (health/priority.py);
    ``today``: the running day, whose day summaries are not complete yet."""
    from health.priority import for_concepts
    from health.series import per_day

    order = order or {}
    sleep_order = order.get("sleep", [])
    episodes = [
        {**e, "prefer": sleep_order.index(e["source"]) if e.get("source") in sleep_order else len(sleep_order)}
        for e in episodes
    ]
    if today is not None:
        observations = [o for o in observations if not running(o, today)]
    rows = [
        {**o, "day": o["day"] + timedelta(days=1)} if (o.get("mapper") or "").startswith(EVENING_MAPPERS) else o
        for o in observations
    ]
    result: dict[str, dict[date, float]] = {}
    for code, days in per_day(rows, prefer=for_concepts(concepts, order)).items():
        concept = concepts.get(code)
        if concept is None or concept.kind != "quantity":
            continue
        result[f"obs:{code}"] = {day: value for day, (value, _source) in days.items()}
    for code, (_feature, func, _requires) in DERIVED.items():  # in order: later ones may use earlier ones
        values = func(episodes, observations, result)
        if values:
            result[code] = values
    return result


def catalogue(concepts) -> dict[str, Feature]:
    """Every feature that can exist: one per quantity concept plus the derived ones."""
    features = {f"obs:{c.code}": concept_feature(c) for c in concepts.values() if c.kind == "quantity"}
    features.update({code: feature for code, (feature, _func, _requires) in DERIVED.items()})
    return features
