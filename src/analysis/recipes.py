"""
Recipes (ADR-0017, section 3): what a person or a service user can order.

A recipe names a method, its parameters (with limits and defaults) and a
version; ``validate`` turns submitted values into checked parameters, the
same for the pages and, later, for service users. Raise a recipe's version
whenever what it produces changes.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from . import methods
from .confounders import BLEEDING, SICK, cycle_controls, ill_days, luteal, without_illness
from .features import outside


@dataclass(frozen=True)
class Param:
    name: str
    label: object
    kind: str  # "feature", "int" or "float"
    default: object = None
    minimum: float | None = None
    maximum: float | None = None
    help: object = ""


@dataclass(frozen=True)
class Source:
    """A study a recipe's method rests on (shown with a link)."""

    label: str
    url: str


@dataclass(frozen=True)
class Recipe:
    key: str
    version: int
    name: object
    description: object
    params: tuple
    run: object
    method: object = ""  # in one or two sentences: what the method is and where it comes from
    sources: tuple = ()
    listed: bool = True  # False: kept only so that older results can still be shown


DAYS = Param("days", _("Period (days back, 0 = everything)"), "int", 0, 0, 3650)
X = Param("x", _("Feature X"), "feature")
BASELINE = Param(
    "baseline",
    _("Compare with your normal value (days before, 0 = off)"),
    "int",
    0,
    0,
    90,
    _(
        "Then every value counts as its deviation from the median of the days before, e.g. 28. A slow "
        "change of your normal value no longer counts."
    ),
)
Y = Param("y", _("Feature Y"), "feature")
HRV = "obs:kindly:hrv.night_rmssd"
# The values with a personal normal range (ADR-0028): (code, on the logarithm,
# the direction that usually goes with strain or too little recovery).
NORMAL_VALUES = (
    (HRV, True, "below"),
    ("obs:loinc:40443-4", False, "above"),  # resting heart rate
    ("obs:loinc:93832-4", False, "below"),  # sleep duration
    ("obs:kindly:cpap.ahi", False, "above"),
)
CYCLE_VALUES = (HRV, "obs:loinc:40443-4")  # values with a known shift in the luteal phase
TOGETHER = 2  # this many values outside on their unfavourable side at once: a note
FRESH_DAYS = 3  # a value counts for "today" if its latest 7-day average is this recent


def _events(source, params, features):
    """Before and after each known event (ADR-0165): every value with enough days on both sides, against the
    person's own past; the share of other days with a difference as large is the p of a Benjamini-Hochberg over the
    values of one event (10 %), which marks a change as unusual."""
    from statsmodels.stats.multitest import multipletests

    from core.rls import current_subject_id

    from . import events
    from .features import CATEGORIES, therapy

    raw = source.matrix(None, None)
    frame = without_illness(raw)
    codes = [
        c
        for c in frame.columns
        if c not in CATEGORIES
        and c not in (events.THERAPY, events.SMOKING_STOP)
        and not outside(features.get(c))
        and getattr(features.get(c), "window", 0) < 6
        and getattr(features.get(c), "recall", 0) < 6
    ]
    found = []
    for event in events.known(current_subject_id(), raw):
        rows = []
        for code in codes:
            if event.kind == "therapy_start" and therapy(code):
                continue  # therapy values exist only after its start
            result = methods.before_after(frame[code], event.day, params["days"])
            if "share" in result:
                rows.append({"code": code, **result})
        if rows:
            unusual, _q, _, _ = multipletests([r["share"] for r in rows], alpha=0.10, method="fdr_bh")
            for row, flag in zip(rows, unusual):
                row["unusual"] = bool(flag)
        rows.sort(key=lambda r: r["share"])
        found.append(
            {"day": event.day.isoformat(), "kind": event.kind, "key": event.key, "source": event.source, "values": rows}
        )
    return raw, {"events": found, "days": params["days"]}


SUNRISE, DAYLIGHT, TEMPERATURE = (
    "obs:kindly:weather.sunrise",
    "obs:kindly:weather.daylight",
    "obs:kindly:weather.temp_mean",
)
WAKE, SHIFT = "derived:sleep_wake", "obs:kindly:shift.kind"
# the questions about the seasons, fixed beforehand (ADR-0165): key, X, Y, least range of X, only free days
SEASON_PAIRS = (
    ("sunrise_wake", SUNRISE, WAKE, 1.0, True),  # Roenneberg et al. 2007; Kantermann et al. 2007
    ("daylight_sleep", DAYLIGHT, "obs:loinc:93832-4", 3.0, False),  # Scott et al. 2025
    ("daylight_pulse", DAYLIGHT, "obs:loinc:40443-4", 3.0, False),  # Quer et al. 2020
    ("temperature_systolic", TEMPERATURE, "obs:loinc:8480-6", 10.0, False),  # Stergiou et al. 2020
    ("temperature_diastolic", TEMPERATURE, "obs:loinc:8462-4", 10.0, False),
)
SWITCH_DAYS = 14  # days after a change of clock time left out: the body takes about two weeks (Kantermann 2007)


def standard_time(frame):
    """Hours of summer time per day (0 or 1) in the application's zone, and the days within SWITCH_DAYS after a
    change of clock time."""
    from datetime import datetime
    from zoneinfo import ZoneInfo

    import pandas as pd
    from django.conf import settings

    zone = ZoneInfo(settings.TIME_ZONE)

    def hours(day) -> float:
        offset = datetime(day.year, day.month, day.day, 12, tzinfo=zone).dst()
        return offset.total_seconds() / 3600 if offset else 0.0

    summer = pd.Series([hours(d) for d in frame.index], index=frame.index, dtype=float)
    switched = summer.diff().fillna(0) != 0
    settling = switched.rolling(SWITCH_DAYS, min_periods=1).max().astype(bool)
    return summer, settling


def _seasons(source, params, features):
    """The questions about the seasons: does Y follow X over the year (methods.season_pair)? Sunrise and waking up
    in standard time, so that the change of clock time does not count as a change of the sun."""
    import pandas as pd

    raw = source.matrix([c for _k, x, y, _s, _f in SEASON_PAIRS for c in (x, y)] + [SHIFT, SICK], None)
    frame = without_illness(raw)
    if len(frame.index):
        summer, settling = standard_time(frame)
        frame = frame.copy()
        if SUNRISE in frame:
            frame[SUNRISE] = frame[SUNRISE] - summer
        if WAKE in frame:
            frame[WAKE] = frame[WAKE] - 60 * summer
            frame.loc[settling, WAKE] = float("nan")
    found = []
    for key, x, y, span, free_only in SEASON_PAIRS:
        days = None
        if free_only and len(frame.index):
            shifts = frame[SHIFT] if SHIFT in frame else None
            days = pd.Series(frame.index.day_of_week >= 5, index=frame.index)
            if shifts is not None and shifts.notna().any():
                days = (shifts == 0) | (shifts.isna() & days)
        found.append({"key": key, "x": x, "y": y, **methods.season_pair(frame, x, y, span, days)})
    return raw, {"pairs": found}


PRAIS_WINSTEN = Source("Turner et al. 2021, BMC Med Res Methodol", "https://doi.org/10.1186/s12874-021-01364-0")
ILLNESS_DAYS = Source("Natarajan et al. 2020, npj Digit Med", "https://doi.org/10.1038/s41746-020-00363-7")
BENJAMINI = Source("Benjamini & Hochberg 1995, J R Stat Soc B", "https://doi.org/10.1111/j.2517-6161.1995.tb02031.x")
JONES_KELLY = Source("Jones & Kelly 2018, Human–Computer Interaction", "https://doi.org/10.1080/07370024.2017.1302334")
FISHER = Source("Fisher et al. 2018, PNAS", "https://doi.org/10.1073/pnas.1711978115")
DAZA = Source("Daza 2018, Methods Inf Med", "https://doi.org/10.3414/ME16-02-0044")
AHRQ = Source(
    "Kravitz, Duan et al. 2014, AHRQ: N-of-1 Trials",
    "https://effectivehealthcare.ahrq.gov/products/n-1-trials/research-2014-5",
)
PLEWS_2012 = Source("Plews et al. 2012, Eur J Appl Physiol", "https://doi.org/10.1007/s00421-012-2354-4")
PLEWS_2013 = Source("Plews et al. 2013, Sports Med", "https://doi.org/10.1007/s40279-013-0071-8")
BUCHHEIT = Source("Buchheit 2014, Front Physiol", "https://doi.org/10.3389/fphys.2014.00073")
NORMAN = Source("Norman, Sloan & Wyrwich 2003, Medical Care", "https://doi.org/10.1097/01.MLR.0000062554.74615.4C")
RADIN = Source("Radin et al. 2020, Lancet Digit Health", "https://doi.org/10.1016/S2589-7500(19)30222-5")
MISHRA = Source("Mishra et al. 2020, Nat Biomed Eng", "https://doi.org/10.1038/s41551-020-00640-6")
PHILLIPS = Source("Phillips et al. 2017, Sci Rep", "https://doi.org/10.1038/s41598-017-03171-4")
BERNAL = Source("Bernal, Cummins & Gasparrini 2017, Int J Epidemiol", "https://doi.org/10.1093/ije/dyw098")
TURNER = Source("Turner et al. 2021, BMC Med Res Methodol", "https://doi.org/10.1186/s12874-021-01364-0")
ROENNEBERG = Source("Roenneberg, Kumar & Merrow 2007, Curr Biol", "https://doi.org/10.1016/j.cub.2006.12.011")
KANTERMANN = Source("Kantermann et al. 2007, Curr Biol", "https://doi.org/10.1016/j.cub.2007.10.025")
STERGIOU = Source("Stergiou et al. 2020, J Hypertens", "https://doi.org/10.1097/HJH.0000000000002341")
MANN = Source("Mann 1945, Econometrica", "https://doi.org/10.2307/1907187")
SEN = Source("Sen 1968, J Am Stat Assoc", "https://doi.org/10.1080/01621459.1968.10480934")
YUE_WANG = Source("Yue & Wang 2004, Water Resour Manag", "https://doi.org/10.1023/B:WARM.0000043140.61082.60")
WINDRED = Source("Windred et al. 2024, Sleep", "https://doi.org/10.1093/sleep/zsad253")


MAX_PATTERNS = 30


def _since(params):
    return timezone.localdate() - timedelta(days=params["days"]) if params.get("days") else None


def _load(source, codes, params):
    """The values asked for, without the days of being ill and around them (ADR-0165, confounders)."""
    frame = source.matrix([*codes, SICK], _since(params))
    return methods.deviation(without_illness(frame), params.get("baseline", 0))


def _discover(source, params, features):
    from .features import outside, therapy

    raw = source.matrix(None, _since(params))
    # therapy values only within the therapy phase (ADR-0071); no days of being ill (ADR-0165)
    paired = without_illness(raw)
    for code in paired.columns:
        if therapy(code):
            started = paired[code][paired[code] > 0]
            if len(started):
                paired.loc[paired.index < started.index[0], code] = float("nan")
    # values that are themselves averages over several days are left out: two unrelated averages move
    # together by their inertia alone (test of 2026-12-07, AN-03; Granger & Newbold 1974)
    paired = paired[
        [
            c
            for c in paired.columns
            if getattr(features.get(c), "window", 0) < 6 and getattr(features.get(c), "recall", 0) < 6
        ]
    ]
    from .features import CATEGORIES

    paired = paired[[c for c in paired.columns if c not in CATEGORIES]]  # a category is context, no value (Z9)
    frame = methods.deviation(paired, params.get("baseline", 0))
    families = {code: f.family for code, f in features.items()}
    # connections that studies establish on the scale of days: tested as a family of their own, one-sided in their
    # direction (ADR-0156, ADR-0165); slower ones (weeks, years) are no question for daily values
    from . import evidence, pairs

    known = evidence.rules()

    def prior(x, y, lag):
        return [(r.key, r.direction) for r in evidence.matching(known, features, x, y, lag) if r.timescale == "day"]

    result = methods.discover(
        frame,
        families,
        params["max_lag"],
        params["fdr"] / 100,
        prior=prior,
        classify=lambda x, y, lag: pairs.classify(features, x, y, lag),
        controls=cycle_controls(raw),  # the menstrual cycle, where there are enough cycles (ADR-0165)
    )
    result["evidence_version"] = evidence.version(known)
    # striking patterns of single values, on the values as measured (ADR-0023)
    # (not for values that are themselves averages over several days: their inertia looks like steps)
    from .features import COUNTERS

    # the weather is no value of the person: no pattern, rhythm or trend of its own (request, 2026-12-08
    codes = sorted(
        c
        for c in raw.columns
        if not getattr(features.get(c), "window", 0)
        and c not in COUNTERS
        and c not in CATEGORIES
        and not outside(features.get(c))
    )
    devices = getattr(source, "device_changes", lambda: [])()
    result["patterns"] = methods.notable_patterns(raw, codes, devices)[:MAX_PATTERNS]
    from . import timing  # weekday, season, cycle (ADR-0095)

    result["timing"] = timing.find(raw, codes)[:MAX_PATTERNS]
    return frame, result


def _association(source, params, features):
    frame = _load(source, [params["x"], params["y"]], params)
    lags = [methods.association(frame, params["x"], params["y"], lag) for lag in range(params["max_lag"] + 1)]
    methods.holm(lags)  # several delays are looked at: corrected together (AN-02)
    return frame, {"lags": lags}


def _compare(source, params, features):
    frame = without_illness(source.matrix([params["x"], params["y"], SICK], _since(params)))
    return frame, methods.compare(frame, params["x"], params["y"], params["lag"], params["threshold"])


def _hrv(source, params, features):
    frame = source.matrix([HRV, SICK], _since(params))
    if HRV not in frame:
        return frame, {"reason": "no_data"}
    return frame, methods.hrv_baseline(frame[HRV], params["window"], skip=ill_days(frame))


def _normal_ranges(source, params, features):
    from core.rls import current_subject_id
    from health.assess import rated

    frame = source.matrix([*(c for c, _log, _worse in NORMAL_VALUES), SICK, BLEEDING], _since(params))
    ill = ill_days(frame) if SICK in frame else None
    phase = luteal(frame)  # resting pulse and HRV follow the cycle (ADR-0165)
    values = []
    for code, log, worse in NORMAL_VALUES:
        if not rated(code, current_subject_id()):
            continue
        if code not in frame or not frame[code].notna().any():
            continue
        result = methods.normal_range(
            frame[code], params["window"], log, skip=ill, cycle=phase if code in CYCLE_VALUES else None
        )
        if result.get("reason"):
            continue
        result["days"] = result["days"][-180:]
        values.append({"code": code, "worse": worse, **result})
    today = timezone.localdate()
    fresh = [v for v in values if (today - _day(v["latest"]["day"])).days <= FRESH_DAYS]
    together = [v["code"] for v in fresh if v["latest"]["state"] == v["worse"] and v["latest"].get("lasting")]
    return frame, {
        "values": values,
        "fresh": [v["code"] for v in fresh],
        "together": together if len(together) >= TOGETHER else [],
        "window": params["window"],
    }


def _day(text):
    from datetime import date

    return date.fromisoformat(text)


def _sleep_regularity(source, params, features):
    import pandas as pd

    periods, nights = source.sleep(_since(params))
    frame = pd.DataFrame(index=pd.to_datetime(nights))
    return frame, methods.sleep_regularity(periods, nights)


def _trends(source, params, features):
    raw = source.matrix(None, None)
    # values that are themselves averages over several days would count twice (their own value is tested)
    codes = sorted(c for c in raw.columns if not getattr(features.get(c), "window", 0) and not outside(features.get(c)))
    windows = (params["days"],) if params.get("days") else methods.TREND_WINDOWS
    return raw, methods.trends(raw, codes, params["fdr"] / 100, windows)


RECIPES = {
    r.key: r
    for r in (
        Recipe(
            "discover",
            14,  # 14: the calendar is context like the weather: no pattern, rhythm or outcome (features.outside)
            _("Discover connections"),
            _(
                "Tests every pair of your features, on the same day and with a delay of up to a few days, and lists the "
                "connections that hold up against chance (false discovery rate) and point the same way in the first and "
                "the second half of your data. They are hypotheses worth a closer look, not findings."
            ),
            (
                Param("max_lag", _("Largest delay (days)"), "int", 2, 0, 3),
                Param("fdr", _("Accepted share of false discoveries (%)"), "int", 10, 1, 20),
                BASELINE,
                DAYS,
            ),
            _discover,
            _(
                "A time-series regression for one person (idiographic analysis), adjusted for trend and weekday, with "
                "errors that depend on the day before (AR(1), Prais-Winsten) and control of the false discovery rate "
                "(Benjamini-Hochberg). A delay is always estimated given the days in between; days of being ill and "
                "around them are left out. Connections that qualified studies establish are tested as a family of "
                "their own, fixed beforehand, and shown with their sources."
            ),
            (JONES_KELLY, FISHER, BENJAMINI, PRAIS_WINSTEN, ILLNESS_DAYS),
        ),
        Recipe(
            "association",
            5,
            _("Does Y go with X?"),
            _(
                "How strongly feature Y moved with feature X on the same day and on the following days, adjusted for "
                "trend and weekday."
            ),
            (X, Y, Param("max_lag", _("Largest delay (days)"), "int", 2, 0, 3), BASELINE, DAYS),
            _association,
            _(
                "A lagged regression on self-tracked time series, as used for N-of-1 analyses, with errors that depend "
                "on the day before (AR(1), Prais-Winsten); each delay given the days in between, the strength as a "
                "partial correlation. Days of being ill and around them are left out."
            ),
            (DAZA, PRAIS_WINSTEN),
        ),
        Recipe(
            "compare",
            3,
            _("Y on days with and without X"),
            _(
                "Compares Y on days after which X was above a threshold with the other days, for example sleep after "
                "a training day. Adjusted for trend and weekday."
            ),
            (
                X,
                Y,
                Param("lag", _("Delay (days): Y this many days after X"), "int", 1, 0, 3),
                Param("threshold", _("X counts as present above"), "float", 0, None, None),
                DAYS,
            ),
            _compare,
            _(
                "The comparison of two conditions in one person, as in an N-of-1 study, but observational: you did not "
                "choose the days at random, so other differences between the days can be behind it."
            ),
            (AHRQ, DAZA),
        ),
        Recipe(
            "trends",
            6,  # 6: no trend of the calendar's values (features.outside)
            _("Trend analysis"),
            _(
                "Looks at every value over the last 30, 90 and 365 days and all your data: which are rising, which falling, and how much. "
                "A trend counts only when it holds up against chance for all values and periods together; striking "
                "are those that moved the value by at least as much as you chose on the trends tab: by default half its "
                "usual spread, about the smallest change that matters in studies of health measures."
            ),
            (
                Param("days", _("Only this period (days back, 0 = 30, 90 and 365 days)"), "int", 0, 0, 3650),
                Param("fdr", _("Accepted share of false discoveries (%)"), "int", 5, 1, 20),
            ),
            _trends,
            _(
                "The Mann-Kendall test for a monotonic trend, corrected for the autocorrelation of daily values "
                "(effective sample size, Yue & Wang), with Sen's slope as the robust size of the trend and control of "
                "the false discovery rate over all values (Benjamini-Hochberg). From climate and environmental "
                "research, where it is the standard for trends in time series."
            ),
            (MANN, SEN, YUE_WANG, BENJAMINI, NORMAN, PLEWS_2012),
        ),
        Recipe(
            "hrv_baseline",
            3,
            _("HRV against your normal range"),
            _(
                "Your night HRV as a 7-day average against your own normal range from the weeks before. Shows "
                "stretches in which it ran clearly below or above your usual value."
            ),
            (
                Param(
                    "window",
                    _("Normal range from the days before"),
                    "int",
                    60,
                    21,
                    90,
                    _("Studies use about 4 to 8 weeks."),
                ),
                DAYS,
            ),
            _hrv,
            _(
                "From HRV-guided training in sports science: the logarithm of RMSSD as a 7-day rolling average, "
                "compared with the range in which that average lay in the weeks before (± 1.5 of its standard "
                "deviations), without days of being ill."
            ),
            (PLEWS_2012, PLEWS_2013, BUCHHEIT),
            listed=False,
        ),  # part of "normal_ranges" since ADR-0028
        Recipe(
            "normal_ranges",
            5,
            _("Normal ranges"),
            _(
                "Night HRV, resting heart rate, sleep duration and, with a CPAP, the AHI as 7-day averages against your "
                "own normal range from the weeks before. Single unusual days are marked, but only the 7-day average "
                "counts: one day outside is common. If several of them are outside on the side that usually goes with "
                "strain or too little recovery at the same time, %(brand)s says so, without guessing the reason."
            ),
            (
                Param(
                    "window",
                    _("Normal range from the days before"),
                    "int",
                    60,
                    21,
                    90,
                    _("Studies use about 4 to 8 weeks."),
                ),
                DAYS,
            ),
            _normal_ranges,
            _(
                "From HRV-guided training in sports science, applied to each value: a 7-day rolling average against "
                "the range in which that average lay in the weeks before (± 1.5 of its standard deviations; HRV on "
                "its logarithm), without days of being ill and around them. Calibrated so that a stable value is "
                "rarely shown outside."
            ),
            (PLEWS_2012, PLEWS_2013, BUCHHEIT, RADIN, MISHRA, ILLNESS_DAYS),
        ),
        Recipe(
            "events",
            1,
            _("Before and after"),
            _(
                "Compares your values in the weeks after a day you know (a medication started or stopped, the start "
                "of a therapy, the day you stopped smoking) with the weeks before, and with how much they usually "
                "change between two such stretches. Days of being ill are left out."
            ),
            (Param("days", _("Days before and after"), "int", 28, 14, 56, _("At least two weeks on each side.")),),
            _events,
            _(
                "An interrupted time series (Bernal, Cummins & Gasparrini 2017), described rather than tested: one "
                "event in one person is one comparison, and tests with a fixed error rate were not reliable for it "
                "(Turner et al. 2021). The three days right before the event are left out, because one often starts "
                "something after a bad stretch. The measure is your own past: how often two stretches of the same "
                "length differed as much without the event."
            ),
            (BERNAL, TURNER),
        ),
        Recipe(
            "seasons",
            1,
            _("Seasons"),
            _(
                "Whether some of your values follow the seasons: waking up on free days and sunrise, sleep and day "
                "length, resting heart rate and day length, blood pressure and temperature. It needs two full years "
                "with both values."
            ),
            (),
            _seasons,
            _(
                "A regression over the whole time with a straight line for slow changes, the weekday and errors that "
                "depend on the day before; clear only when the connection holds in every single year, because a "
                "season comes back and a slow drift does not. Sunrise and waking up in standard time, the two weeks "
                "after a change of clock time left out (Roenneberg et al. 2007; Kantermann et al. 2007)."
            ),
            (ROENNEBERG, KANTERMANN, STERGIOU),
        ),
        Recipe(
            "sleep_regularity",
            1,
            _("Sleep regularity"),
            _(
                "How regular your sleep is: how likely you are asleep (or awake) at the same time 24 hours later. "
                "100 means every day exactly the same, 0 a pattern without any regularity."
            ),
            (DAYS,),
            _sleep_regularity,
            _(
                "The Sleep Regularity Index from sleep research, computed minute by minute from your recorded "
                "sleep; in large studies, regularity was linked to health independently of sleep duration."
            ),
            (PHILLIPS, WINDRED),
        ),
    )
}


def validate(recipe: Recipe, raw: dict, features: dict) -> tuple[dict, list]:
    """Checked parameters and error messages; ``features``: what the person
    has data for."""
    params, errors = {}, []
    for p in recipe.params:
        value = raw.get(p.name, "")
        value = "" if value is None else str(value).strip()
        if value == "" and p.default is not None:
            params[p.name] = p.default
            continue
        if p.kind == "feature":
            if value not in features:
                errors.append(_("Choose a feature for “%(name)s”.") % {"name": p.label})
            else:
                params[p.name] = value
            continue
        from core.numbers import parse_or_none

        number = parse_or_none(value, whole=p.kind == "int")  # I18N-02
        if number is None or (p.kind == "int" and number != int(number)):
            errors.append(_("“%(name)s” must be a number.") % {"name": p.label})
            continue
        number = int(number) if p.kind == "int" else number
        if (p.minimum is not None and number < p.minimum) or (p.maximum is not None and number > p.maximum):
            errors.append(
                _("“%(name)s” must lie between %(low)s and %(high)s.")
                % {"name": p.label, "low": p.minimum, "high": p.maximum}
            )
            continue
        params[p.name] = number
    if not errors and "x" in params and params.get("x") == params.get("y"):
        errors.append(_("Choose two different features."))
    return params, errors
