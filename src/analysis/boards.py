"""
The analysis workspace (ADR-0021): tabs ("boards") with charts the person
puts together, in the spirit of intervals.icu's compare page.

A board is plain JSON: periods (shown as colours in every chart, to compare
them) and charts. This module checks a board (``clean``), builds the
starting tabs (``defaults``) and computes what the charts show
(``compute``). All computing is here, in Python, on the daily feature matrix
of the analysis; the browser only draws (static/js/board.js).

Chart types:

* ``line``: one to four values over time, as line, points or bars; each
  value in its own panel or, for one period, on one common scale (distance
  from its average in standard deviations), never two y-axes;
* ``scatter``: X against Y, Y optionally on a later day, with a trend line
  and the plain correlation per period;
* ``table``: averages per period, month, week or weekday, with the change
  against the first period;
* ``box``: boxplots (Tukey) per period, weekday, month or week;
* ``hist``: the distribution of each value, the periods side by side;
* ``calendar``: one value as a calendar heat map, a year per block.

On a line chart the person can switch on layers over the values: up to two
moving averages, a trend line (Sen's slope, tested with Mann-Kendall,
corrected for autocorrelation) and a smooth trend curve (LOESS); see
``methods.trend_test`` and ``methods.trend_curve``.

Per value a transformation (unchanged, 7-day average, deviation from the
normal value, logarithm) and per chart a filter of days (all, training
days, days without training, weekdays, weekend).
"""

from __future__ import annotations

import math
import re
from datetime import date, timedelta

from django.utils import formats
from django.utils.dates import WEEKDAYS
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

MAX_BOARDS = 12
MAX_CHARTS = 12
MAX_VALUES = 4
MAX_PERIODS = 4
MAX_TABLE_ROWS = 60
MIN_TREND = 10  # days with both values before a trend line is drawn
TRAINING = "derived:training_day"

TYPES = {
    "line": gettext_lazy("Over time"),
    "scatter": gettext_lazy("X against Y"),
    "box": gettext_lazy("Boxplot"),
    "hist": gettext_lazy("Distribution"),
    "calendar": gettext_lazy("Calendar"),
    "table": gettext_lazy("Table"),
    "pattern": gettext_lazy("Patterns"),
}
RESOLUTIONS = {"day": gettext_lazy("Days"), "week": gettext_lazy("Weeks"), "month": gettext_lazy("Months")}
TRANSFORMS = {
    "none": gettext_lazy("unchanged"),
    "avg7": gettext_lazy("7-day average"),
    "avg": gettext_lazy("rolling average"),
    "dev": gettext_lazy("deviation from your normal value"),
    "log": gettext_lazy("logarithm"),
}
MARKS = {"line": gettext_lazy("Line"), "points": gettext_lazy("Points"), "bars": gettext_lazy("Bars")}
SCALES = {"own": gettext_lazy("One below the other"), "common": gettext_lazy("One scale")}
FILTERS = {
    "all": gettext_lazy("All days"),
    "training": gettext_lazy("Training days"),
    "rest": gettext_lazy("Days without training"),
    "weekday": gettext_lazy("Monday to Friday"),
    "weekend": gettext_lazy("Saturday and Sunday"),
}
GROUPS = {
    "period": gettext_lazy("Per period"),
    "month": gettext_lazy("Per month"),
    "week": gettext_lazy("Per week"),
    "weekday": gettext_lazy("Per weekday"),
}
MA_WINDOWS = (3, 7, 14, 28, 56, 90)  # days of a moving average shown over a line chart
MAX_MA = 2
MAX_BOXES = 60  # week boxes: the most recent
MAX_OUTLIERS = 40
MIN_BOX_DAYS = 5  # fewer days: the days themselves, no box
CALENDAR_YEARS = 5
PRESETS = {
    "14": gettext_lazy("Last 14 days"),
    "30": gettext_lazy("Last 30 days"),
    "60": gettext_lazy("Last 60 days"),
    "90": gettext_lazy("Last 90 days"),
    "180": gettext_lazy("Last 180 days"),
    "365": gettext_lazy("Last 365 days"),
    "730": gettext_lazy("Last 2 years"),
    "year": gettext_lazy("This year"),
    "last_year": gettext_lazy("Last year"),
    "all": gettext_lazy("All"),
}
WIDTHS = (1, 2, 3)  # columns of a three-column grid
NORMAL_DAYS = 28  # the normal value: median of the 28 days before


# --- Checking ---------------------------------------------------------------------------------------


def _choice(value, options, default):
    return value if value in options else default


def _day(value):
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        return None


def _period(raw) -> dict | None:
    if not isinstance(raw, dict):
        return None
    if raw.get("preset") in PRESETS:
        return {"preset": raw["preset"]}
    start, end = _day(raw.get("start")), _day(raw.get("end"))
    if start and end:
        start, end = min(start, end), max(start, end)
        start = max(start, end - timedelta(days=3650))
        period = {"start": start.isoformat(), "end": end.isoformat()}
        name = raw.get("name")
        if isinstance(name, str) and name.strip():  # a named period (ADR-0028), kept with its dates
            period["name"] = name.strip()[:60]
        return period
    return None


MAX_WINDOW = 28  # days of a rolling average


def _value(raw, available) -> dict | None:
    if not isinstance(raw, dict) or raw.get("f") not in available:
        return None
    value = {"f": raw["f"], "t": _choice(raw.get("t"), TRANSFORMS, "none")}
    if value["t"] == "avg":
        window = raw.get("w")
        value["w"] = window if isinstance(window, int) and 2 <= window <= MAX_WINDOW else 7
    return value


def _chart(raw, available, number: int) -> dict | None:
    if not isinstance(raw, dict):
        return None
    kind = _choice(raw.get("type"), TYPES, "line")
    values = [v for v in (_value(v, available) for v in (raw.get("values") or [])[:MAX_VALUES]) if v]
    chart = {
        "id": raw["id"] if re.fullmatch(r"c\d{1,6}", str(raw.get("id", ""))) else f"c{number}",
        "type": kind,
        "title": str(raw.get("title") or "")[:80].strip(),
        "width": raw.get("width") if raw.get("width") in WIDTHS else 1,
        "filter": _choice(raw.get("filter"), FILTERS, "all"),
    }
    if kind == "scatter":
        x = _value(raw.get("x"), available)
        if not x or not values:
            return None
        lag = raw.get("lag")
        chart.update(values=values[:1], x=x, lag=lag if lag in (0, 1, 2, 3) else 0)
    elif kind in ("table", "box"):
        if not values:
            return None
        chart.update(values=values, group=_choice(raw.get("group"), GROUPS, "period"))
        if kind == "table":
            chart["sums"] = raw.get("sums") is True
    elif kind == "hist":
        if not values:
            return None
        chart.update(values=values)
    elif kind in ("pattern", "calendar"):
        if not values:
            return None
        chart.update(values=values[:1])
    else:
        if not values:
            return None
        ma = raw.get("ma") if isinstance(raw.get("ma"), list) else []
        chart.update(
            values=values,
            mark=_choice(raw.get("mark"), MARKS, "line"),
            scale=_choice(raw.get("scale"), SCALES, "own"),
            res=_choice(raw.get("res"), RESOLUTIONS, "day"),
            ma=sorted({w for w in ma if w in MA_WINDOWS and not isinstance(w, bool)})[:MAX_MA],
            trend=raw.get("trend") is True,
            curve=raw.get("curve") is True,
        )
    return chart


def clean(config, available) -> dict:
    """A board as it may be stored: unknown values, kinds and options left
    out, limits kept. ``available``: the feature codes with data."""
    config = config if isinstance(config, dict) else {}
    periods = [p for p in (_period(p) for p in (config.get("periods") or [])[:MAX_PERIODS]) if p] or [{"preset": "90"}]
    charts, seen = [], set()
    for number, raw in enumerate((config.get("charts") or [])[:MAX_CHARTS], start=1):
        chart = _chart(raw, available, number)
        if chart is None:
            continue
        while chart["id"] in seen:
            chart["id"] = f"c{int(chart['id'][1:]) + 100}"
        seen.add(chart["id"])
        charts.append(chart)
    return {"periods": periods, "charts": charts}


# --- The starting tabs -----------------------------------------------------------------------------

SLEEP_H, DEEP, SCORE = "obs:loinc:93832-4", "obs:kindly:sleep.deep", "obs:kindly:sleep.score"
HRV, PULSE, STEPS = "obs:kindly:hrv.night_rmssd", "obs:loinc:40443-4", "obs:loinc:41950-7"
LOAD, ACTIVE, STRESS = "derived:training_load_7d", "obs:kindly:energy.active", "derived:stress_awake"
AHI, USAGE, BATTERY = "obs:kindly:cpap.ahi", "obs:kindly:cpap.usage", "obs:kindly:body_battery.max"
BALANCE, BALANCE_7D = "derived:energy_balance", "derived:energy_balance_7d"
INTAKE, BURNED, WEIGHT = "obs:kindly:nutrition.energy", "obs:kindly:energy.total", "obs:loinc:29463-7"
ESTIMATE = "derived:energy_burned_weight"


def defaults(available) -> list[tuple[str, dict]]:
    """Tabs for the start, from what the person has data for."""

    def line(title, codes, width=2, mark="line", t="avg7"):
        values = [{"f": c, "t": t} for c in codes if c in available][:MAX_VALUES]
        return (
            {"type": "line", "title": title, "values": values, "mark": mark, "scale": "own", "width": width}
            if values
            else None
        )

    def scatter(title, x, y, lag):
        if x in available and y in available:
            return {
                "type": "scatter",
                "title": title,
                "x": {"f": x, "t": "none"},
                "values": [{"f": y, "t": "none"}],
                "lag": lag,
                "width": 1,
            }
        return None

    def table(codes):
        values = [{"f": c, "t": "none"} for c in codes if c in available][:MAX_VALUES]
        return {"type": "table", "title": "", "values": values, "group": "month", "width": 3} if values else None

    tabs = [
        (
            _("Sleep and recovery"),
            [
                line(_("Sleep and recovery"), [SLEEP_H, HRV, PULSE]),
                scatter("", STEPS, SLEEP_H, 1),
                scatter("", STRESS, DEEP, 1),
                table([SLEEP_H, DEEP, HRV, PULSE]),
            ],
        ),
        (
            _("Activity and training"),
            [
                line(_("Activity"), [STEPS, ACTIVE, LOAD], mark="bars", t="none"),
                scatter("", LOAD, HRV, 1),
                scatter("", STEPS, BATTERY, 1),
                table([STEPS, ACTIVE, LOAD]),
            ],
        ),
        (
            _("CPAP"),
            [
                line(_("CPAP"), [AHI, USAGE]),
                scatter("", USAGE, SCORE, 0),
                scatter("", PULSE, AHI, 1),
                table([AHI, USAGE]),
            ],
        ),
        (
            _("Energy and weight"),
            [
                line(_("Energy balance"), [BALANCE], mark="bars", t="none"),
                line(_("Energy and weight"), [INTAKE, BURNED, BALANCE_7D, WEIGHT]),
                line(_("Energy burned according to diary and weight"), [ESTIMATE, BURNED], t="none"),
                table([INTAKE, BURNED, BALANCE, WEIGHT]),
            ],
        ),
    ]
    result = []
    for name, charts in tabs:
        charts = [c for c in charts if c]
        if charts:
            config = clean(
                {
                    "periods": [{"preset": "90"}],
                    "charts": [{**c, "id": f"c{i}"} for i, c in enumerate(charts, start=1)],
                },
                available,
            )
            result.append((name, config))
    return result


# --- Computing --------------------------------------------------------------------------------------


def codes_of(config) -> set[str]:
    codes = set()
    for chart in config["charts"]:
        codes |= {v["f"] for v in chart["values"]}
        if chart.get("x"):
            codes.add(chart["x"]["f"])
        if chart["filter"] in ("training", "rest"):
            codes.add(TRAINING)
    return codes


MARGIN_DAYS = 60  # before the first period: rolling averages and shifts look back (DA-09)


def since_of(config: dict, today: date) -> date | None:
    """The first day a board's charts can need, or None for "all" (DA-09: read a window, not everything)."""
    if any(p.get("preset") == "all" for p in config["periods"]):
        return None
    return min(period_range(p, today, today)[0] for p in config["periods"]) - timedelta(days=MARGIN_DAYS)


def period_range(period: dict, today: date, first: date) -> tuple[date, date]:
    preset = period.get("preset")
    if preset and preset.isdigit():
        return today - timedelta(days=int(preset) - 1), today
    if preset == "year":
        return date(today.year, 1, 1), today
    if preset == "last_year":
        return date(today.year - 1, 1, 1), date(today.year - 1, 12, 31)
    if preset == "all":
        return min(first, today), today
    return date.fromisoformat(period["start"]), date.fromisoformat(period["end"])


def _date(day: date) -> str:
    return formats.date_format(day, "SHORT_DATE_FORMAT")


def period_label(period: dict, start: date, end: date) -> str:
    if period.get("preset") in PRESETS:
        return str(PRESETS[period["preset"]])
    if period.get("name"):
        return period["name"]
    return f"{_date(start)} – {_date(end)}"


def transform(series, kind: str, window: int = 7):
    import numpy as np

    if kind == "avg7":
        return series.rolling(7, min_periods=4).mean()
    if kind == "avg":
        return series.rolling(window, min_periods=max(1, (window + 1) // 2)).mean()
    if kind == "dev":
        return series - series.shift(1).rolling(NORMAL_DAYS, min_periods=NORMAL_DAYS // 2).median()
    if kind == "log":
        return np.log(series.where(series > 0))
    return series


def day_filter(frame, kind: str):
    """True on the days the filter keeps."""
    import pandas as pd

    index = frame.index
    if kind == "weekday":
        return pd.Series(index.day_of_week < 5, index=index)
    if kind == "weekend":
        return pd.Series(index.day_of_week >= 5, index=index)
    if kind in ("training", "rest"):
        training = frame[TRAINING] if TRAINING in frame else pd.Series(float("nan"), index=index)
        return (training == 1) if kind == "training" else (training == 0)
    return pd.Series(True, index=index)


CLOCKS = {
    "derived:sleep_onset": "min",
    "derived:sleep_wake": "min",
    "obs:kindly:weather.sunrise": "h",
    "obs:kindly:weather.sunset": "h",
}


def _meta(value: dict, features: dict) -> dict:
    from health.units import DURATION_UNITS, is_duration, label

    from .present import short_name

    feature = features.get(value["f"])
    decimals = feature.decimals if feature else 1
    unit = label(feature.unit) if feature else ""
    if value["t"] == "log":
        unit, decimals = "ln", 2
    name = short_name(feature, value["f"])
    if value["t"] == "avg":
        suffix = " (" + _("average of %(n)s days") % {"n": value["w"]} + ")"
    else:
        suffix = "" if value["t"] == "none" else f" ({TRANSFORMS[value['t']]})"
    # A time of day is shown as one (request, 2026-12-08: "waking up 400 min" was no time): minutes or hours since midnight
    clock = CLOCKS.get(value["f"]) if value["t"] in ("none", "avg", "avg7") else None
    if clock:
        unit = ""
    # a duration in minutes and hours ("7 h 30 min", not 450 min); a difference of one too, not a log or a z-value
    duration = (
        DURATION_UNITS[feature.unit]
        if feature
        and not clock
        and value["t"] in ("none", "avg", "avg7", "dev")
        and is_duration(feature.unit, value["f"].removeprefix("obs:"))
        else None
    )
    return {
        "code": value["f"],
        "name": name,
        "label": name + suffix,
        "full": str(feature.name) if feature else value["f"],
        "unit": unit,
        "decimals": decimals,
        "transform": value["t"],
        "clock": clock,
        "duration": duration,
        "additive": value["f"] in ADDITIVE and value["t"] == "none",
    }


def _points(series, start, end, mask, decimals, res="day"):
    part = series[(series.index >= str(start)) & (series.index <= str(end))]
    part = part[mask.reindex(part.index, fill_value=False)].dropna()
    if res != "day" and len(part):  # the mean of each week (from Monday) or calendar month, dated at its start
        part = part.resample("W-MON" if res == "week" else "MS", label="left", closed="left").mean().dropna()
    return [[day.date().isoformat(), round(float(v), decimals + 2)] for day, v in part.items()]


def _column(frame, code):
    import pandas as pd

    return frame[code] if code in frame else pd.Series(float("nan"), index=frame.index)


def _inside(series, start, end, mask):
    """The series within the period, NaN on the days the filter leaves out."""
    part = series[(series.index >= str(start)) & (series.index <= str(end))]
    return part.where(mask.reindex(part.index, fill_value=False))


def _round(points, decimals):
    return [[day, round(v, decimals + 2)] for day, v in points]


def trend_layer(series, decimals: int) -> dict | None:
    """The trend line of one series with the test's verdict."""
    from . import methods

    result = methods.trend_test(series)
    if result is None:
        return None
    return {
        **{k: (round(v, decimals + 3) if isinstance(v, float) else v) for k, v in result.items()},
        "direction": methods.trend_words(result),
        "words": _trend_words(result),
    }


def _trend_words(result) -> str:
    from . import methods

    return {"rising": _("rising"), "falling": _("falling"), "none": _("no clear trend")}[methods.trend_words(result)]


def _line(chart, frame, ranges, features, mask):
    from . import methods

    values = [_meta(v, features) for v in chart["values"]]
    series = []
    for i, v in enumerate(chart["values"]):
        data = transform(_column(frame, v["f"]), v["t"], v.get("w", 7))
        decimals = values[i]["decimals"]
        kept = data.where(mask.reindex(data.index, fill_value=False)) if len(data) else data
        # with a filter of days only some days of a window are kept: then one is enough
        least = (lambda w: (w + 1) // 2) if chart["filter"] == "all" else (lambda w: 1)
        averages = {w: kept.rolling(w, min_periods=least(w)).mean() for w in chart.get("ma", [])}
        for j, (start, end) in enumerate(ranges):
            item = {
                "value": i,
                "period": j,
                "points": _points(data, start, end, mask, decimals, chart.get("res", "day")),
            }
            if averages:
                item["ma"] = [
                    {"w": w, "points": _points(avg, start, end, mask | True, decimals)} for w, avg in averages.items()
                ]
            if chart.get("trend") or chart.get("curve"):
                part = _inside(data, start, end, mask)
                if chart.get("trend"):
                    item["trend"] = trend_layer(part, decimals)
                if chart.get("curve"):
                    item["curve"] = _round(methods.trend_curve(part), decimals)
            series.append(item)
    stats = _stats(chart, frame, ranges, features, values, mask) if len(frame.index) else []
    return {
        "values": values,
        "series": series,
        "stats": stats,
        "mark": chart["mark"],
        "res": chart.get("res", "day"),
        "scale": chart["scale"] if len(ranges) == 1 and len(values) > 1 else "own",
        "ma": chart.get("ma", []),
        "trend": chart.get("trend", False),
        "curve": chart.get("curve", False),
    }


MAX_STAT_PAIRS = 6


def _describe(series, clock) -> dict:
    """Day values of one period: count, mean, median, spread, range."""
    known = series.dropna()
    result = {"n": int(len(known))}
    if len(known) >= 2:
        result.update(
            {
                k: float(v)
                for k, v in (
                    ("mean", known.mean()),
                    ("median", known.median()),
                    ("sd", known.std()),
                    ("min", known.min()),
                    ("max", known.max()),
                )
            }
        )
        if clock == "h":  # the spread of a time of day in minutes
            result["sd"] *= 60
    return result


def _pair_rows(a, b, fa, fb, start, end, mask) -> list:
    """Two values of one period, on day values (not on averages: they make a connection look stronger):
    correlation (Pearson, Spearman) and the effect the analysis uses (after trend and weekday, with the
    dependence on the day before; ADR-0105), on the same day and one day apart in both directions. The
    weather is never the later value (request, 2026-12-08."""
    import pandas as pd

    from . import methods
    from .features import outside
    from .present import timing

    rows = []
    for first, second, f1, f2, lag in ((a, b, fa, fb, 0), (a, b, fa, fb, 1), (b, a, fb, fa, 1)):
        if lag and outside(f2) and not outside(f1):
            continue
        if outside(f2) and not outside(f1):  # the weather first
            first, second, f1, f2 = second, first, f2, f1
        frame = pd.concat({"x": first.where(mask), "y": second.where(mask)}, axis=1)
        frame = frame[(frame.index >= str(start)) & (frame.index <= str(end))]
        both = pd.concat({"x": frame["x"].shift(lag), "y": frame["y"]}, axis=1).dropna()
        row = {"x": first.name, "y": second.name, "when": str(timing(f1, f2, lag)), "lag": lag, "n": int(len(both))}
        if len(both) >= 10 and both["x"].std() > 0 and both["y"].std() > 0:
            row["r"] = float(both["x"].corr(both["y"]))
            row["rho"] = float(both["x"].corr(both["y"], method="spearman"))
        found = methods.association(frame, "x", "y", lag)
        if "effect" in found:
            row.update(effect=found["effect"], low=found["low"], high=found["high"], p=found["p"])
        else:
            row["reason"] = found.get("reason")
        rows.append(row)
    return rows


def _stats(chart, frame, ranges, features, values, mask) -> list:
    """Per period: the day values of every value and, for two or more, every pair (at most six)."""
    from itertools import combinations

    raw = []
    for v, meta in zip(chart["values"], values):
        column = _column(frame, v["f"]).rename(meta["label"])
        raw.append(column.reindex(frame.index) if len(frame.index) else column)
    keep = mask.reindex(frame.index, fill_value=False) if len(frame.index) else mask
    result = []
    for start, end in ranges:
        inside = [
            s[(s.index >= str(start)) & (s.index <= str(end)) & keep.reindex(s.index, fill_value=False)] for s in raw
        ]
        pairs = []
        for i, j in list(combinations(range(len(raw)), 2))[:MAX_STAT_PAIRS]:
            for row in _pair_rows(
                raw[i].rename(values[i]["name"]),
                raw[j].rename(values[j]["name"]),
                features.get(chart["values"][i]["f"]),
                features.get(chart["values"][j]["f"]),
                start,
                end,
                keep,
            ):
                pairs.append(row)
        result.append({"values": [_describe(s, m.get("clock")) for s, m in zip(inside, values)], "pairs": pairs})
    return result


def _trend(xs, ys) -> dict | None:
    n = len(xs)
    if n < MIN_TREND:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    if sxx == 0 or syy == 0:
        return None
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    slope = sxy / sxx
    return {"slope": slope, "intercept": my - slope * mx, "r": sxy / math.sqrt(sxx * syy), "n": n}


def _scatter(chart, frame, ranges, features, mask):
    import pandas as pd

    from .present import timing
    from .templatetags.analysis_text import strength

    xv, yv = chart["x"], chart["values"][0]
    xm, ym = _meta(xv, features), _meta(yv, features)
    lag = chart["lag"]
    x = transform(_column(frame, xv["f"]), xv["t"], xv.get("w", 7))
    y = transform(_column(frame, yv["f"]), yv["t"], yv.get("w", 7))
    both = pd.concat({"x": x, "y": y.shift(-lag), "keep": mask}, axis=1)  # each row: X's day, Y lag days later
    periods = []
    for start, end in ranges:
        rows = both[(both.index >= str(start)) & (both.index <= str(end)) & (both["keep"] == True)]  # noqa: E712
        rows = rows[["x", "y"]].dropna()
        xs, ys = [float(v) for v in rows["x"]], [float(v) for v in rows["y"]]
        trend = _trend(xs, ys)
        if trend:
            trend["words"] = str(strength(trend["r"]))
        periods.append(
            {
                "points": [
                    [round(a, xm["decimals"] + 2), round(b, ym["decimals"] + 2), d.date().isoformat()]
                    for a, b, d in zip(xs, ys, rows.index)
                ],
                "trend": trend,
            }
        )
    fx, fy = features.get(xv["f"]), features.get(yv["f"])
    return {"x": xm, "y": ym, "lag": lag, "when": timing(fx, fy, lag), "periods": periods}


def _mean(values):
    values = [float(v) for v in values if v is not None and not (isinstance(v, float) and math.isnan(v))]
    return (sum(values) / len(values), len(values)) if values else (None, 0)


# Values that add up over days (ADR-0028): a table may show their sum per row.
ADDITIVE = frozenset(
    {
        "obs:loinc:41950-7",
        "obs:kindly:activity.moderate_minutes",
        "obs:kindly:activity.vigorous_minutes",
        "obs:kindly:energy.active",
        "obs:kindly:energy.total",
        "obs:kindly:activity.distance",
        "obs:kindly:activity.floors",
        "obs:kindly:training.duration",
        "obs:kindly:training.distance",
        "obs:kindly:training.energy",
    }
)


def _table(chart, frame, ranges, features, mask, labels):
    """Per row (period, month, week or weekday) the average per day of each
    value, with how many days it rests on; with ``sums`` also the sum of
    values that add up. Months and weeks show the change against the row
    before; a row the period only partly covers says so."""
    values = [_meta(v, features) for v in chart["values"]]
    data = [transform(_column(frame, v["f"]), v["t"], v.get("w", 7)) for v in chart["values"]]
    rows = []
    for j, (start, end) in enumerate(ranges):
        inside = (
            (frame.index >= str(start))
            & (frame.index <= str(end))
            & mask.reindex(frame.index, fill_value=False).to_numpy()
        )
        days = frame.index[inside]
        if chart["group"] == "period":
            groups = [(labels[j], days)]
        elif chart["group"] == "weekday":
            groups = [(str(WEEKDAYS[k]), [d for d in days if d.weekday() == k]) for k in range(7)]
        else:
            key = (lambda d: (d.year, d.month)) if chart["group"] == "month" else (lambda d: tuple(d.isocalendar())[:2])
            buckets: dict = {}
            for day in days:
                buckets.setdefault(key(day), []).append(day)
            groups = []
            for k, members in sorted(buckets.items(), reverse=True):
                name = (
                    formats.date_format(members[0], "F Y")
                    if chart["group"] == "month"
                    else _("Week %(week)s/%(year)s") % {"week": k[1], "year": k[0]}
                )
                groups.append((name, members, _calendar_days(chart["group"], k, start, end)))
        groups = [g if len(g) == 3 else (*g, None) for g in groups]
        before = None
        for name, members, expected in groups:
            cells = []
            for i, series in enumerate(data):
                known = series.reindex(members).tolist() if len(members) else []
                mean, n = _mean(known)
                cell = {"mean": None if mean is None else round(mean, values[i]["decimals"] + 1), "n": n}
                if chart.get("sums") and values[i]["additive"] and n:
                    cell["sum"] = round(mean * n, values[i]["decimals"])
                cells.append(cell)
            row = {"period": j, "label": name, "cells": cells}
            if expected:
                row["expected"] = expected
            rows.append(row)
            if before is not None and chart["group"] in ("month", "week"):
                for cell, older in zip(before["cells"], cells):  # the newer row (shown above) against this one
                    if cell["mean"] is not None and older["mean"] is not None:
                        cell["delta"] = round(cell["mean"] - older["mean"], 4)
            before = row
    rows = rows[:MAX_TABLE_ROWS]
    if chart["group"] == "period" and len(rows) > 1:
        for row in rows[1:]:
            for cell, first in zip(row["cells"], rows[0]["cells"]):
                if cell["mean"] is not None and first["mean"] is not None:
                    cell["delta"] = round(cell["mean"] - first["mean"], 4)
    return {"values": values, "rows": rows, "group": chart["group"]}


def _calendar_days(group, key, start, end) -> int:
    """How many days of this month or week lie in the period."""
    import calendar

    if group == "month":
        first = date(key[0], key[1], 1)
        last = date(key[0], key[1], calendar.monthrange(key[0], key[1])[1])
    else:
        first = date.fromisocalendar(key[0], key[1], 1)
        last = first + timedelta(days=6)
    return max(0, (min(last, end) - max(first, start)).days + 1)


def _groups(group, days, label):
    """(name, days) per box: the period, each weekday, month or week."""
    from django.utils.dates import WEEKDAYS_ABBR

    if group == "period":
        return [(label, list(days))]
    if group == "weekday":
        return [(str(WEEKDAYS_ABBR[k]), [d for d in days if d.weekday() == k]) for k in range(7)]
    key = (lambda d: (d.year, d.month)) if group == "month" else (lambda d: tuple(d.isocalendar())[:2])
    buckets: dict = {}
    for day in days:
        buckets.setdefault(key(day), []).append(day)
    result = []
    for k, members in sorted(buckets.items()):
        name = (
            formats.date_format(members[0], "M Y")
            if group == "month"
            else _("W%(week)s/%(year)s") % {"week": k[1], "year": str(k[0])[2:]}
        )
        result.append((name, members))
    return result[-MAX_BOXES:]


def _box(chart, frame, ranges, features, mask, labels):
    from . import methods

    values = [_meta(v, features) for v in chart["values"]]
    keep = mask.reindex(frame.index, fill_value=False).to_numpy()
    boxes, categories = [], []
    for i, v in enumerate(chart["values"]):
        data = transform(_column(frame, v["f"]), v["t"], v.get("w", 7))
        decimals = values[i]["decimals"]
        for j, (start, end) in enumerate(ranges):
            days = frame.index[(frame.index >= str(start)) & (frame.index <= str(end)) & keep]
            for name, members in _groups(chart["group"], days, labels[j]):
                category = name if chart["group"] != "period" else str(j)
                if category not in categories:
                    categories.append(category)
                part = data.reindex(members).dropna()
                stats = methods.box_stats(part.tolist())
                if stats is None:
                    continue
                stats = {k: (round(x, decimals + 2) if isinstance(x, float) else x) for k, x in stats.items()}
                stats["few"] = stats["n"] < MIN_BOX_DAYS
                outside = part if stats["few"] else part[(part < stats["low"]) | (part > stats["high"])]
                stats["outliers"] = [
                    [d.date().isoformat(), round(float(x), decimals + 2)]
                    for d, x in outside.iloc[:MAX_OUTLIERS].items()
                ]
                boxes.append({"value": i, "period": j, "category": categories.index(category), "label": name, **stats})
    if chart["group"] == "period":
        categories = list(labels)
    return {"values": values, "group": chart["group"], "categories": categories, "boxes": boxes}


def _hist(chart, frame, ranges, features, mask):
    import numpy as np

    from . import methods

    values = [_meta(v, features) for v in chart["values"]]
    panels = []
    for i, v in enumerate(chart["values"]):
        data = transform(_column(frame, v["f"]), v["t"], v.get("w", 7))
        parts = [_inside(data, start, end, mask).dropna() for start, end in ranges]
        edges = methods.histogram_edges([x for part in parts for x in part.tolist()])
        periods = []
        for part in parts:
            if not edges or not len(part):
                periods.append({"n": int(len(part)), "counts": [], "median": None, "mean": None})
                continue
            counts, _e = np.histogram(part.to_numpy(dtype=float), bins=edges)
            periods.append(
                {
                    "n": int(len(part)),
                    "counts": [int(c) for c in counts],
                    "median": round(float(part.median()), values[i]["decimals"] + 2),
                    "mean": round(float(part.mean()), values[i]["decimals"] + 2),
                }
            )
        panels.append({"value": i, "edges": [round(e, values[i]["decimals"] + 3) for e in edges], "periods": periods})
    return {"values": values, "panels": panels}


CALENDAR_STEPS = 7


def _calendar(chart, frame, ranges, features, mask):
    """One value per day, coloured by its size: seven steps between the 2nd
    and the 98th percentile of all periods shown (so single outliers do not
    take the whole scale)."""
    import numpy as np

    value = chart["values"][0]
    meta = _meta(value, features)
    data = transform(_column(frame, value["f"]), value["t"], value.get("w", 7))
    periods, known = [], []
    for start, end in ranges:
        start = max(start, date(end.year - CALENDAR_YEARS + 1, 1, 1))
        part = _inside(data, start, end, mask)
        days = [
            [d.date().isoformat(), None if math.isnan(x) else round(float(x), meta["decimals"] + 2)]
            for d, x in part.items()
        ]
        known += [x for _d, x in days if x is not None]
        periods.append({"start": start.isoformat(), "end": end.isoformat(), "days": days})
    breaks = []
    if len(known) >= 2:
        low, high = (float(x) for x in np.percentile(known, [2, 98]))
        if high > low:
            breaks = [
                round(low + (high - low) * k / CALENDAR_STEPS, meta["decimals"] + 2) for k in range(CALENDAR_STEPS + 1)
            ]
    return {"value": meta, "periods": periods, "breaks": breaks}


def _words(p) -> str:
    if p is None:
        return ""
    if p < 0.01:
        return _("clear")
    if p < 0.05:
        return _("recognisable")
    return _("no clear difference")


def _pattern(chart, frame, ranges, features, mask):
    """Patterns of one value in the first period (methods: weekday profile,
    months, trend, autocorrelation, changes of level)."""
    from . import methods

    value = chart["values"][0]
    meta = _meta(value, features)
    start, end = ranges[0]
    series = transform(_column(frame, value["f"]), value["t"], value.get("w", 7))
    series = series[(series.index >= str(start)) & (series.index <= str(end))]
    series = series.where(mask.reindex(series.index, fill_value=False))
    weekdays = methods.weekday_profile(series)
    tested = trend_layer(series, meta["decimals"])
    if weekdays:
        weekdays["words"] = _words(weekdays["p"])
    trend = methods.trend(series)  # the level line; the verdict and the slope from the trend test
    if trend:
        if tested:
            trend.update(
                slope=tested["slope"],
                low=tested["low"],
                high=tested["high"],
                p=tested["p"],
                words=tested["words"],
                line=tested,
            )
        else:
            trend["words"] = _("no clear trend")
    return {
        "value": meta,
        "daily": _points(series, start, end, mask, meta["decimals"]),
        "weekdays": weekdays,
        "months": methods.month_profile(series),
        "trend": trend,
        "acf": methods.autocorrelation(series),
        "changes": methods.change_points(series),
    }


def compute(config: dict, frame, features: dict, today: date) -> dict:
    """What every chart of a board shows. ``frame``: the daily matrix with at
    least the board's codes (``codes_of``), over all days."""
    import pandas as pd

    first = frame.index.min().date() if len(frame.index) else today
    ranges = [period_range(p, today, first) for p in config["periods"]]
    labels = [period_label(p, s, e) for p, (s, e) in zip(config["periods"], ranges)]
    if len(frame.index):  # every day of every period present, so filters and shifts see real days
        low, high = (
            min(min(s for s, _e in ranges), frame.index.min().date()),
            max(max(e for _s, e in ranges), frame.index.max().date()),
        )
        frame = frame.reindex(pd.date_range(low, high, freq="D"))
    periods = [
        {"label": label, "start": s.isoformat(), "end": e.isoformat(), "days": (e - s).days + 1}
        for label, (s, e) in zip(labels, ranges)
    ]
    charts = {}
    for chart in config["charts"]:
        mask = day_filter(frame, chart["filter"]) if len(frame.index) else pd.Series(dtype=bool)
        if chart["type"] == "scatter":
            body = _scatter(chart, frame, ranges, features, mask)
        elif chart["type"] == "table":
            body = _table(chart, frame, ranges, features, mask, labels)
        elif chart["type"] == "box":
            body = _box(chart, frame, ranges, features, mask, labels)
        elif chart["type"] == "hist":
            body = _hist(chart, frame, ranges, features, mask)
        elif chart["type"] == "calendar":
            body = _calendar(chart, frame, ranges, features, mask)
        elif chart["type"] == "pattern":
            body = _pattern(chart, frame, ranges, features, mask)
        else:
            body = _line(chart, frame, ranges, features, mask)
        charts[chart["id"]] = {"type": chart["type"], "filter": str(FILTERS[chart["filter"]]), **body}
    return {"periods": periods, "charts": charts}


def options(features: dict, available) -> dict:
    """What the chart editor offers (texts in the person's language)."""
    from health.about import about

    from .features import FAMILY_NAMES

    order = list(FAMILY_NAMES)
    values = sorted(
        (c for c in available if c in features),
        key=lambda c: (
            order.index(features[c].family) if features[c].family in order else len(order),
            str(features[c].name),
        ),
    )
    return {
        "values": [
            {
                "code": c,
                "name": str(features[c].name),
                "about": about(c),
                "area": str(FAMILY_NAMES.get(features[c].family, features[c].family)),
            }
            for c in values
        ],
        "types": {k: str(v) for k, v in TYPES.items()},
        "transforms": {k: str(v) for k, v in TRANSFORMS.items()},
        "marks": {k: str(v) for k, v in MARKS.items()},
        "scales": {k: str(v) for k, v in SCALES.items()},
        "filters": {k: str(v) for k, v in FILTERS.items()},
        "groups": {k: str(v) for k, v in GROUPS.items()},
        "resolutions": {k: str(v) for k, v in RESOLUTIONS.items()},
        "ma_windows": list(MA_WINDOWS),
        "presets": {k: str(v) for k, v in PRESETS.items()},
        "limits": {"charts": MAX_CHARTS, "values": MAX_VALUES, "periods": MAX_PERIODS},
    }
