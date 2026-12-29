"""
One assessment per value, the same on every page (ADR-0071).

The start page used to compare the latest single value with the median of
the days shown in its card, while the analysis page compared the 7-day
average with the personal range of ADR-0028. Both could disagree, even in
direction. Now each value has exactly one main number and one way of
rating it, and every page asks this module:

* values with a personal range (night HRV, resting heart rate, sleep
  duration, AHI; analysis.recipes.NORMAL_VALUES): the 7-day average against
  that range, taken from the same daily analysis the analysis page shows;
  the last night is extra information;
* all others: the last complete day against the middle half of the last
  90 complete days ("your usual range");
* amounts that grow over the day (steps, calories, what was eaten) count
  only when the day is over: today's value is shown as "so far today",
  never compared with whole days.

Where a recognised recommendation exists (sleep: at least seven hours,
Watson et al. 2015), the personal range and the recommendation are named in
the same sentence, so "within your usual range" can't sound like "enough".
"""

from __future__ import annotations

from datetime import date, timedelta

from django.utils import formats
from django.utils.translation import gettext as _
from django.utils.translation import ngettext

SLEEP, RESTING, HRV, AHI, STEPS = (
    "loinc:93832-4",
    "loinc:40443-4",
    "kindly:hrv.night_rmssd",
    "kindly:cpap.ahi",
    "loinc:41950-7",
)
USUAL_DAYS = 90  # the usual range of values without a personal range: the middle half of these days
MIN_USUAL_DAYS = 14
# The side that usually goes with strain or too little recovery (as analysis.recipes.NORMAL_VALUES);
# values not named here are not rated good or bad, only "more" or "less".
WORSE = {HRV: "below", RESTING: "above", SLEEP: "below", AHI: "above", STEPS: "below"}
# Values that grow over the day: today's is "so far", not a day's value.
RUNNING_DOMAINS = {"activity", "nutrition"}
RUNNING_CODES = {"kindly:hydration.intake", "kindly:stress.avg", "kindly:stress.max", "kindly:body_battery.min"}
# Recognised recommendations: (the limit, the side that falls short, the source's key in analysis.advice).
SLEEP_HOURS = 7
NO_NORM = {HRV}  # no general norm exists; what counts is the person's own course
# The order of the one thing the statement of the day names, by medical relevance
# (not by the size of the deviation).
PRIORITY = (AHI, RESTING, SLEEP, HRV, STEPS)


def rated(code: str, subject_id=None) -> bool:
    """Whether a value may be rated against the person's usual range. The AHI says how well a CPAP device works:
    rating it is a medical part of its own (core.medical, ADR-0145, ADR-0193)."""
    from core.medical import allowed

    return code.removeprefix("obs:") != AHI or allowed("cpap_rating", subject_id)


def duration(hours: float) -> str:
    """6.02 -> "6 h 1 min" (decimal hours are hard to read)."""
    minutes = round(hours * 60)
    h, m = divmod(minutes, 60)
    if not h:
        return _("%(m)s min") % {"m": m}
    return _("%(h)s h %(m)s min") % {"h": h, "m": m} if m else _("%(h)s h") % {"h": h}


def show(value: float, concept, decimals: int | None = None) -> str:
    """The value with its unit, as people read it."""
    from .units import CLOCK_CODES, amount, is_duration, label

    if is_duration(concept.unit, concept.code) or concept.code in CLOCK_CODES:
        return amount(value, concept.unit, concept.decimals, code=concept.code)
    decimals = concept.decimals if decimals is None else decimals
    number = formats.number_format(round(value, decimals), decimals, force_grouping=True)
    unit = label(concept.unit)
    if concept.code == STEPS:
        return _("%(n)s steps") % {"n": number}
    return f"{number} {unit}".strip()


def running(concept) -> bool:
    return bool(RUNNING_DOMAINS & set(concept.domains or ())) or concept.code in RUNNING_CODES


def _words(state: str, code: str, strong: bool = False) -> str:
    """How a value lies against the usual range, in words, never by arrow or colour alone."""
    if state == "within":
        return _("within your usual range")
    worse = WORSE.get(code)
    if state == "above":
        if worse == "above":
            return _("clearly above your usual range") if strong else _("above your usual range")
        if worse == "below":
            return _("above your usual range, usually a good sign")
        return _("clearly more than usual") if strong else _("more than usual")
    if worse == "below":
        return _("clearly below your usual range") if strong else _("below your usual range")
    if worse == "above":
        return _("below your usual range, usually a good sign")
    return _("clearly less than usual") if strong else _("less than usual")


def tone(state: str | None, code: str) -> str:
    """neutral within the range or without a known direction; else the side."""
    if not state or state == "within" or code not in WORSE:
        return "neutral"
    return "attention" if state == WORSE[code] else "good"


def with_guideline(rating: str, state: str | None, limit: str) -> str:
    """ "below your usual range, and below the recommended …": "but" only where the two point different ways
    (request, 2026-12-08."""
    if state == "below":
        return _("%(rating)s, and %(guideline)s") % {"rating": rating, "guideline": limit}
    return _("%(rating)s, but %(guideline)s") % {"rating": rating, "guideline": limit}


def guideline(code: str, value: float | None) -> str | None:
    """The recommendation, where the value falls short of it."""
    if code == SLEEP and value is not None and value < SLEEP_HOURS:
        return _("below the recommended %(n)s hours or more") % {"n": SLEEP_HOURS}
    return None


def no_norm(code: str) -> str | None:
    if code in NO_NORM:
        return _(
            "There is no general norm for HRV; it differs a lot from person to person. What matters is how "
            "yours develops."
        )
    return None


def _quantiles(values):
    ordered = sorted(values)

    def at(q):
        position = (len(ordered) - 1) * q
        low = int(position)
        high = min(low + 1, len(ordered) - 1)
        return ordered[low] + (ordered[high] - ordered[low]) * (position - low)

    return at(0.25), at(0.75), at(0.1), at(0.9)


def edge_places(value: float, normal: dict, concept) -> int:
    """Enough decimals that a value outside the range does not read as its edge: "38 ms, above 34 ms – 38 ms"
    becomes "38,4 ms, above 34,1 ms – 38,2 ms" (request, 2026-12-12."""
    places = concept.decimals
    edge = {"above": normal.get("high"), "below": normal.get("low")}.get(normal.get("state"))
    if edge is None:
        return places
    while places < concept.decimals + 2 and round(value, places) == round(edge, places):
        places += 1
    return places


def assess(
    concept, days: dict, normal: dict | None = None, today: date | None = None, rate: bool = True
) -> dict | None:
    """The main number, its rating and the words for one value.

    ``days``: {day: (value, source)} as health.views._daily gives them;
    ``normal``: the value's latest entry of the daily normal ranges
    ({"value", "low", "high", "state", "day"}), if it has one;
    ``rate``: False shows the last value only, against nothing (``rated``)."""
    from .views import source_label

    today = today or date.today()
    if not days:
        return None
    code = concept.code
    last = max(days)
    so_far = None
    complete = dict(days)
    if running(concept) and last == today:
        so_far = show(days[last][0], concept)
        complete.pop(last)
    result = {
        "code": code,
        "so_far": so_far,
        "state": None,
        "tone": "neutral",
        "words": "",
        "guideline": None,
        "no_norm": no_norm(code),
        "band": None,
        "aggregation": "day",
    }
    if normal and rate:
        state, value = normal["state"], normal["value"]
        latest_day = max(complete) if complete else last
        places = edge_places(value, normal, concept)
        result.update(
            aggregation="avg7",
            places=places,
            value=show(value, concept, places),
            raw=value,
            day=date.fromisoformat(normal["day"]),
            label=_("7-day average"),
            state=state,
            tone=tone(state, code),
            words=_words(state, code),
            band=(normal["low"], normal["high"]),
            range=f"{show(normal['low'], concept, places)} – {show(normal['high'], concept, places)}",
            guideline=guideline(code, value),
            source=source_label(days[latest_day][1]),
            source_key=days[latest_day][1],
            source_day=latest_day,
        )
        if complete:
            night = latest_day
            result["single"] = {
                "day": night,
                "value": show(complete[night][0], concept),
                "label": _("Last night") if "sleep" in (concept.domains or ()) or code == HRV else _("Last value"),
            }
        return result
    if not complete:
        result.update(value=None, label=_("so far today"))
        return result
    shown = max(complete)
    value, source = complete[shown]
    result.update(
        value=show(value, concept),
        raw=value,
        day=shown,
        source=source_label(source),
        source_key=source,
        source_day=shown,
        label=_("Yesterday")
        if shown == today - timedelta(days=1) and so_far is not None
        else (_("Today") if shown == today else formats.date_format(shown, "SHORT_DATE_FORMAT")),
    )
    before = [v for d, (v, _s) in complete.items() if shown - timedelta(days=USUAL_DAYS) <= d < shown]
    if rate and len(before) >= MIN_USUAL_DAYS:
        low, high, very_low, very_high = _quantiles(before)
        state = "below" if value < low else ("above" if value > high else "within")
        strong = value < very_low or value > very_high
        # a single day: words, but no colour (one short day is common; colour is for the 7-day averages)
        result.update(
            state=state,
            tone="neutral",
            words=_words(state, code, strong),
            band=(low, high),
            range=f"{show(low, concept)} – {show(high, concept)}",
            guideline=guideline(code, value),
        )
    return result


def sentence(concept, found: dict) -> str:
    """The whole assessment in one sentence, for screen readers and the statement of the day."""
    from .views import short_name

    parts = [f"{short_name(concept)}: {found.get('label', '')} {found.get('value') or ''}".strip()]
    if found.get("words"):
        rating = found["words"]
        if found.get("range"):
            rating += f" ({found['range']})"
        if found.get("guideline"):
            rating = with_guideline(rating, found.get("state"), found["guideline"])
        parts.append(rating)
    if found.get("so_far"):
        parts.append(_("so far today: %(v)s") % {"v": found["so_far"]})
    return ", ".join(parts) + "."


def statement(found: dict, names: dict, now: frozenset = frozenset()) -> dict | None:
    """The statement of the day (ADR-0071): how things are overall, the one
    thing worth noticing (by medical relevance), nothing more. ``found``:
    {code: assess(...)} of the values with a rating; ``names``: {code: name}.
    None when nothing can be said yet. ``now``: the person's circumstances (core.circumstances): the sentence
    about the recommended hours of sleep rests where the suggestion does (ADR-0179)."""
    from core import circumstances as C

    sleep_rests = bool(now & {C.ILL, C.POSTPARTUM, C.MINOR})
    # only the 7-day averages: a single day says too little to speak of
    rated = {c: f for c, f in found.items() if f and f.get("state") and f["aggregation"] == "avg7"}
    if not rated:
        return None
    notable = [
        c
        for c in PRIORITY
        if c in rated
        and (rated[c]["tone"] == "attention" or (rated[c].get("guideline") and not (c == SLEEP and sleep_rests)))
    ]
    within = sum(f["state"] == "within" for f in rated.values())
    if within == len(rated):
        overall = _("Your values are within your usual range.")
    elif within * 2 >= len(rated):
        overall = _("Most of your values are within your usual range.")
    else:
        overall = _("Several of your values are outside your usual range.")
    if not notable:
        # Outside the usual range, but none in a direction that needs attention: say which, not
        # "nothing stands out" right after "several are outside" (request, 2026-12-08: that contradicted itself).
        outside = [c for c, f in rated.items() if f["state"] != "within"]
        if not outside:
            return {"overall": overall, "notable": _("Nothing stands out today."), "link": None}
        shown = ", ".join(str(names.get(c, c)) for c in outside[:3]) + (" …" if len(outside) > 3 else "")
        text = ngettext(
            "Outside your usual range: %(names)s, in a direction that does not point to a problem.",
            "Outside your usual range: %(names)s, none of them in a direction that points to a problem.",
            len(outside),
        ) % {"names": shown}
        return {"overall": "", "notable": text, "link": None}
    code = notable[0]
    f = rated[code]
    if code == SLEEP and f.get("guideline") and f["tone"] != "attention":
        text = _("Your sleep was shorter than the recommended %(n)s hours this week (on average %(v)s).") % {
            "n": SLEEP_HOURS,
            "v": f["value"],
        }
    else:
        text = _("%(name)s: %(words)s (%(value)s, %(label)s).") % {
            "name": names.get(code, code),
            "words": f["words"],
            "value": f["value"],
            "label": f["label"],
        }
    return {"overall": overall, "notable": text, "link": "advice"}
