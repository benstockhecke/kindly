"""
The kind of a value (ADR-0157, decision E4): whether a day's value is a measurement, a yes or no, a level, an
amount of the day, one half of a pair, a laboratory value or the body weight. The kind decides how a value is
summed up over days: one rule "7-day average for everything" is simple, but wrong for a yes or no ("used on the
day: 0" in a week with three days of use) and for levels (FUI-03).

The kind belongs to the concept, so that every page sums up alike (overview, focus, widgets, guest view). The
concept table has no field for it; this directory says it by code and by a few plain rules.
"""

from __future__ import annotations

MEASURE, YES_NO, LEVEL, AMOUNT, PAIR, LAB, WEIGHT = "measure", "yes_no", "level", "amount", "pair", "lab", "weight"

SYS, DIA = "loinc:8480-6", "loinc:8462-4"
BODY_WEIGHT = "loinc:29463-7"
# the amounts of a day: a week is their sum, not their mean
AMOUNTS = frozenset(
    {
        "kindly:alcohol.drinks",
        "kindly:alcohol.grams",
        "kindly:training.load",
        "kindly:training.duration",
        "kindly:training.energy",
        "kindly:training.distance",
        "kindly:training.volume",
        "kindly:training.sets",
        "kindly:training.elevation_gain",
    }
)
EXPLICIT = {SYS: PAIR, DIA: PAIR, BODY_WEIGHT: WEIGHT, **{c: AMOUNT for c in AMOUNTS}}
# The second half of a pair is shown with the first ("127/84" in one card and one column, Wickens & Carswell 1995).
PAIRS = {SYS: DIA}
SECOND_OF_PAIR = {v: k for k, v in PAIRS.items()}
# After how many days without a value a value is an old state (FA-05); laboratory values never are.
STALE_AFTER = {MEASURE: 7, PAIR: 7, LEVEL: 7, AMOUNT: 7, YES_NO: 3, WEIGHT: 14, LAB: None}


def kind_of(concept) -> str:
    if concept.code in EXPLICIT:
        return EXPLICIT[concept.code]
    domains = list(concept.domains or [])
    if "lab" in domains[:1] or getattr(concept, "entry_group", "") == "lab":
        return LAB
    low, high, decimals = concept.plausible_min, concept.plausible_max, concept.decimals
    if low == 0 and high == 1 and decimals == 0:
        return YES_NO
    if concept.unit == "{score}" and low == 0 and high is not None and high <= 5 and decimals == 0:
        return LEVEL  # 0–4 bleeding, 0–5 urges: the highest level counts, not the mean
    return MEASURE
