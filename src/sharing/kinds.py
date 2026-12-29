"""
A value summed up by its kind (ADR-0157, E4; health/value_kinds.py), the same for the overview of all people, the
focus cards of the person view, the widgets of the start page and the guest view:

=========  =========================================  ======================================================
kind       example                                    shown
=========  =========================================  ======================================================
measure    resting heart rate, sleep                  7-day average
yes_no     used on the day                            "days with ... in 7 days: 3", 28 days beside
level      bleeding 0–4, urge 0–5                     highest level of the last 7 days, the latest beside
amount     standard drinks, training load             sum of 7 days, the weekly mean of the 4 weeks before
pair       blood pressure                             "127/84" in one card and one column
lab        HbA1c, cholesterol                         latest report with its day, never "old"
weight     body weight                                latest value, change over 30 days
=========  =========================================  ======================================================

Only summing up what the person entered or measured: no thresholds, no judgement (docs/zweckbestimmung.md).
"""

from __future__ import annotations

from datetime import date, timedelta
from statistics import mean

from django.utils import formats
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy, pgettext_lazy

from health.value_kinds import (
    AMOUNT,
    DIA,
    LAB,
    LEVEL,
    MEASURE,
    PAIR,
    PAIRS,
    SECOND_OF_PAIR,
    STALE_AFTER,
    SYS,
    WEIGHT,
    YES_NO,
    kind_of,
)

from .roles import BP, LOAD_WEEK, MEAL_DAYS, MINUTES, SESSIONS

# Short heads for the columns (AP3: long heads made the table scroll sideways); the full name goes into the title.
SHORT = {
    BP: gettext_lazy("Blood pressure"),
    "loinc:40443-4": gettext_lazy("Resting pulse"),
    "loinc:93832-4": gettext_lazy("Sleep"),
    "loinc:29463-7": gettext_lazy("Weight"),
    "loinc:41950-7": gettext_lazy("Steps"),
    "kindly:hrv.night_rmssd": gettext_lazy("HRV"),
    "kindly:cpap.ahi": gettext_lazy("AHI"),
    "kindly:glucose.mean": gettext_lazy("Glucose"),
    "kindly:hydration.intake": gettext_lazy("Drunk"),
    "kindly:mind.mood": gettext_lazy("Mood"),
    "kindly:mind.tension": gettext_lazy("Tension"),
    "kindly:mind.energy": gettext_lazy("Energy"),
    "kindly:mind.restless": gettext_lazy("Restlessness"),
    "kindly:mind.activities_done": gettext_lazy("Activities"),
    "kindly:recovery.used": gettext_lazy("Days with use"),
    "kindly:alcohol.drinks": gettext_lazy("Drinks"),
    "kindly:mind.urge_substance": gettext_lazy("Urge"),
    "kindly:women.bleeding": gettext_lazy("Bleeding"),
    "kindly:nutrition.energy": gettext_lazy("Energy intake"),
    "kindly:activity.moderate_minutes": gettext_lazy("Movement"),
    "kindly:stress.avg": gettext_lazy("Stress"),
    "kindly:body_battery.max": gettext_lazy("Body Battery"),
    MEAL_DAYS: gettext_lazy("Meals logged"),
    SESSIONS: pgettext_lazy("training", "Sessions"),
    MINUTES: gettext_lazy("Minutes"),
    LOAD_WEEK: gettext_lazy("Training load"),
}
NUTRITION_ENERGY, TRAINING, LOAD = "kindly:nutrition.energy", "kindly:training.duration", "kindly:training.load"
# the summaries of several days or values: what they need
NEEDS = {
    BP: (SYS, DIA),
    MEAL_DAYS: (NUTRITION_ENERGY,),
    SESSIONS: (TRAINING,),
    MINUTES: (TRAINING,),
    LOAD_WEEK: (LOAD,),
}


def _d(day) -> str:
    return formats.date_format(day, "d.m.") if day else ""


def _num(value, concept) -> str:
    from .present import _fmt

    return _fmt(value, concept)


def _within(days: dict, today: date, n: int, offset: int = 0) -> dict:
    return {d: v for d, v in days.items() if offset <= (today - d).days < offset + n}


def short_name(code: str, concept=None) -> str:
    if code in SHORT:
        return str(SHORT[code])
    if concept is None:
        return code
    from health.views import short_name as shorter

    return shorter(concept).split(",")[0]


def needed(code) -> tuple:
    """The concept codes a column or card needs."""
    code = code[0] if isinstance(code, tuple) else code
    return NEEDS.get(code, (code,))


def summary(code, data: dict, concepts: dict, today: date | None = None) -> dict | None:
    """One value (or summary) by its kind; None when nothing of it is shared or there."""
    today = today or date.today()
    mode = "auto"
    if isinstance(code, tuple):
        code, mode = code
    if code in NEEDS and code not in concepts:
        return _composite(code, data, concepts, today)
    if code not in data or code not in concepts or not data[code]:
        return None
    concept, days = concepts[code], data[code]
    kind = kind_of(concept)
    if kind == PAIR and code in PAIRS:
        return _composite(BP, data, concepts, today)
    last = max(days)
    after = STALE_AFTER[kind]
    stale = after is not None and (today - last).days > after
    base = {
        "code": code,
        "kind": kind,
        "name": concept.name,
        "short": short_name(code, concept),
        "unit": _unit(concept),
        "day": last,
        "last": _num(days[last], concept),
        "stale": stale,
        "days_without": (today - last).days,
        "value": None,
    }
    week = _within(days, today, 7)
    if mode == "last":  # the latest value (the nursing round: last night, 5.7)
        return {**base, "main": base["last"], "caption": _("latest on %(date)s") % {"date": _d(last)}}
    if mode == "yesterday":
        yesterday = today - timedelta(days=1)
        value = days.get(yesterday)
        return {
            **base,
            "main": _num(value, concept) if value is not None else "",
            "value": value,
            "caption": _("yesterday"),
        }
    if kind == YES_NO:
        yes7 = sum(1 for v in week.values() if v >= 0.5)
        yes28 = sum(1 for v in _within(days, today, 28).values() if v >= 0.5)
        stale_caption = _("no entries since %(date)s") % {"date": _d(last)}
        return {
            **base,
            "unit": "",
            "main": _("%(n)s of 7") % {"n": yes7},
            "value": yes7,
            "caption": stale_caption
            if stale
            else _("days with a yes in the last 7 days · 28 days: %(n)s") % {"n": yes28},
        }
    if kind == LEVEL:
        if not week:
            return {**base, "main": base["last"], "caption": _("last state on %(date)s") % {"date": _d(last)}}
        top = max(week.values())
        return {
            **base,
            "main": _num(top, concept),
            "value": top,
            "caption": _("highest of the last 7 days · latest %(value)s on %(date)s")
            % {"value": base["last"], "date": _d(last)},
        }
    if kind == AMOUNT:
        total = sum(week.values())
        before = [sum(_within(days, today, 7, 7 * n).values()) for n in range(1, 5)]
        return {
            **base,
            "main": _num(total, concept),
            "value": total,
            "caption": _("sum of the last 7 days · weekly mean of the 4 weeks before: %(value)s")
            % {"value": _num(mean(before), concept)},
        }
    if kind == LAB:
        return {
            **base,
            "stale": False,
            "main": base["last"],
            "value": days[last],
            "caption": _("latest report of %(date)s") % {"date": formats.date_format(last, "SHORT_DATE_FORMAT")},
        }
    if kind == WEIGHT:
        earlier = _within(days, today, 7, 30) or _within(days, today, 14, 23)
        change = ""
        if earlier and not stale:
            diff = days[last] - mean(earlier.values())
            change = ("+" if diff > 0 else "−" if diff < 0 else "±") + _num(abs(diff), concept)
        caption = _("latest on %(date)s") % {"date": _d(last)}
        if change:
            caption += " · " + _("change over 30 days: %(value)s") % {"value": f"{change} {base['unit']}".strip()}
        return {**base, "main": base["last"], "value": days[last], "change": change, "caption": caption}
    # a measurement: the 7-day average
    if week and not stale:
        average = mean(week.values())
        return {
            **base,
            "main": _num(average, concept),
            "value": average,
            "week_day": max(week),
            "caption": _("7-day average up to %(date)s · latest %(value)s on %(date_last)s")
            % {"date": _d(max(week)), "value": base["last"], "date_last": _d(last)},
        }
    return {
        **base,
        "main": base["last"],
        "value": days[last],
        "caption": _("last state %(value)s on %(date)s") % {"value": base["last"], "date": _d(last)},
    }


def _unit(concept) -> str:
    from .present import _unit as unit

    return unit(concept)


def _composite(code, data, concepts, today) -> dict | None:
    if code == BP:
        sys_days, dia_days = data.get(SYS) or {}, data.get(DIA) or {}
        both = sorted(set(sys_days) & set(dia_days))
        if not both or SYS not in concepts:
            return None
        concept = concepts[SYS]
        last = both[-1]
        week = [d for d in both if (today - d).days < 7]
        stale = (today - last).days > STALE_AFTER[PAIR]
        latest = f"{_num(sys_days[last], concept)}/{_num(dia_days[last], concept)}"
        base = {
            "code": BP,
            "kind": PAIR,
            "name": _("Blood pressure"),
            "short": str(SHORT[BP]),
            "unit": _unit(concept),
            "day": last,
            "last": latest,
            "stale": stale,
            "days_without": (today - last).days,
            "value": sys_days[last],
        }
        if week and not stale:
            main = f"{_num(mean(sys_days[d] for d in week), concept)}/{_num(mean(dia_days[d] for d in week), concept)}"
            return {
                **base,
                "main": main,
                "count": len(week),
                "week_day": week[-1],
                "caption": _("7-day average up to %(date)s · latest %(value)s on %(date_last)s")
                % {"date": _d(week[-1]), "value": latest, "date_last": _d(last)},
            }
        return {
            **base,
            "main": latest,
            "caption": _("last state %(value)s on %(date)s") % {"value": latest, "date": _d(last)},
        }
    source = data.get(NEEDS[code][0]) or {}
    if not source:
        return None
    last = max(source)
    week = _within(source, today, 7)
    base = {
        "code": code,
        "kind": "summary",
        "name": str(SHORT[code]),
        "short": str(SHORT[code]),
        "unit": "",
        "day": last,
        "stale": (today - last).days > 7,
        "days_without": (today - last).days,
    }
    if code in (MEAL_DAYS, SESSIONS):
        n = sum(1 for v in week.values() if v > 0)
        before = [sum(1 for v in _within(source, today, 7, 7 * k).values() if v > 0) for k in range(1, 5)]
        caption = (
            _("days with meals logged in the last 7 days")
            if code == MEAL_DAYS
            else _("days with training in the last 7 days · the 4 weeks before: %(value)s a week")
            % {"value": formats.number_format(mean(before), 1)}
        )
        return {**base, "main": _("%(n)s of 7") % {"n": n}, "value": n, "caption": caption}
    concept = concepts.get(NEEDS[code][0])
    total = sum(week.values())
    before = [sum(_within(source, today, 7, 7 * k).values()) for k in range(1, 5)]
    return {
        **base,
        "unit": _unit(concept) if concept and code == MINUTES else "",
        "value": total,
        "main": _num(total, concept) if concept else str(round(total)),
        "caption": _("sum of the last 7 days · weekly mean of the 4 weeks before: %(value)s")
        % {"value": _num(mean(before), concept) if concept else str(round(mean(before)))},
    }


def covers(code) -> set:
    """The codes a column or card stands for (the pair hides its second half)."""
    code = code[0] if isinstance(code, tuple) else code
    if code in PAIRS or code == BP:
        return {SYS, DIA, BP}
    if code in SECOND_OF_PAIR:
        return {SYS, DIA, BP}
    return {code}


__all__ = ["summary", "short_name", "needed", "covers", "MEASURE", "LAB"]
