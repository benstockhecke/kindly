"""
Which pairs of values are a real question (ADR-0165, layer 2).

Before: two values of the same area (family) were never paired. That hid independent measurements (blood pressure
and resting pulse, body temperature and resting pulse, weight and headaches, muscle soreness and training, activities
and mood, the sleep diary and the watch), and it let the same measurement through when it crossed areas (pulse in
sleep and resting pulse from the same sensor). Now a pair is left out because of what the two values are:

* the same **measure**: one device or one sitting of the diary (mood, energy and tension answered together);
* the same **signal** on the same day: one sensor in the same night (resting pulse, HRV, breathing, SpO2 of the
  watch); a day later is a question again;
* the same **construct** at any delay: one thing noted twice (alcohol in the food diary and in the drinks diary);
* computed from one another (``features.constructed``), weather as an outcome, values averaged over 6 days or more.

Pairs that everyday life explains (``features.obvious``) are tested in a family of their own, so they do not dilute
the false discovery rate of the others (review of 2026-12-12: up to 48-66 % false findings among the rest).
"""

from __future__ import annotations

# code (without "obs:") or prefix -> measure; anything else: the feature's area (family)
MEASURES = (
    # vital signs
    ("loinc:8480-6", "blood_pressure"),
    ("loinc:8462-4", "blood_pressure"),
    ("loinc:8310-5", "body_temperature"),
    ("loinc:2339-0", "glucose_self"),
    # body
    ("body.pain", "pain"),
    ("body.headache", "headache"),
    ("headache.", "headache"),
    ("q.hit6", "headache"),
    ("q.midas", "headache"),
    ("body.stomach", "stomach"),
    ("illness.", "illness"),
    ("def.tinnitus.", "tinnitus"),
    # training
    ("soreness.", "soreness"),
    ("training.feel", "readiness"),
    # wellbeing: the state noted in one sitting stays one measure; what one did is another
    ("mind.activities_", "activities"),
    ("mind.pleasure", "activities"),
    ("mind.mastery", "activities"),
    ("mind.rested", "felt_night"),
    # sleep: the diary is what one felt, the watch what it measured
    ("sleepdiary.", "sleep_diary"),
    # women's health
    ("women.hot_flush", "menopause"),
    ("women.night_sweats", "menopause"),
    ("q.mrs", "menopause"),
    # alcohol and tobacco: the urge and what one took
    ("smoking.craving", "craving"),
    ("recovery.used", "craving"),
    # stress
    ("calendar.", "calendar"),
    ("tasks.", "tasks"),
    # men's health
    ("men.nocturia", "night_water"),
)

# one sensor in the same night: not two observations on the same day
SIGNALS = {
    "night_pulse": (
        "loinc:40443-4",
        "hrv.",
        "hr.day_min",
        "respiration.",
        "spo2.",
        "sleep.hr_avg",
        "sleep.respiration_avg",
        "sleep.spo2_",
        "polar.recharge_status",
        "polar.ans_charge",
    ),
    "cpap_night": ("cpap.",),
}

# one thing noted twice: never paired
CONSTRUCTS = {
    "alcohol": ("nutrition.alcohol", "alcohol."),
    "felt_energy": ("mind.energy", "men.energy", "training.feel"),
    "felt_sleep": ("mind.rested", "sleepdiary.quality"),
    "night_pulse_twice": ("sleep.hr_avg", "cpap.pulse_avg"),
    "night_spo2_twice": ("spo2.avg", "sleep.spo2_avg", "cpap.spo2_avg"),
}


def _plain(code: str) -> str:
    return code.removeprefix("obs:").removeprefix("kindly:")


def _match(code: str, prefixes) -> bool:
    """The code is one of ``prefixes`` or starts with one (``"hrv."`` covers every HRV value)."""
    plain = _plain(code)
    return any(plain.startswith(p) for p in prefixes)


def measure(code: str, feature) -> str:
    plain = _plain(code)
    for prefix, name in MEASURES:
        if plain.startswith(prefix):
            return name
    return getattr(feature, "family", None) or code


def _group(code: str, groups: dict) -> set[str]:
    return {name for name, prefixes in groups.items() if _match(code, prefixes)}


# Values measured now and then, not daily (laboratory, skinfolds, body height) or set by the person (targets, limits):
# no connection from day to day (request, 2026-12-12: "Wenn das Natrium höher war, war der Blutdruck am nächsten Tag …")
SPARSE = ("skinfold.", "body.fat_skinfold", "loinc:8302-2", "glucose.target_", "energy.hr_limit", "lab.")


def sparse(code: str, feature) -> bool:
    return getattr(feature, "family", None) == "lab" or _match(code, SPARSE)


def classify(features: dict, x: str, y: str, lag: int) -> str:
    """ "skip", "expected" or "explore" for X with Y ``lag`` days later."""
    from .features import constructed, obvious, outside

    fx, fy = features.get(x), features.get(y)
    if sparse(x, fx) or sparse(y, fy):
        return "skip"
    if measure(x, fx) == measure(y, fy):
        return "skip"
    if _group(x, CONSTRUCTS) & _group(y, CONSTRUCTS):
        return "skip"
    if lag == 0 and _group(x, SIGNALS) & _group(y, SIGNALS):
        return "skip"
    if outside(fx) and outside(fy):
        return "skip"
    if outside(fy) and not outside(fx) and lag > 0:
        return "skip"  # the weather after a value of the person cannot be its outcome
    if fx is not None and fy is not None and (constructed(fx, fy, lag) or (lag == 0 and constructed(fy, fx, 0))):
        return "skip"
    if fx is not None and fy is not None and (obvious(fx, fy, lag) or (lag == 0 and obvious(fy, fx, 0))):
        return "expected"
    return "explore"
