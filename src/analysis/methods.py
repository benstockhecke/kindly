"""
The statistical methods of the engine (ADR-0017, section 4).

All of them work on the daily matrix (one row per calendar day) and take the
pitfalls of one person's time series into account:

* trend (a bent line, so slow changes too) and weekday are adjusted for
  (both make many things move together),
* the errors may depend on the day before (AR(1), estimated from neighbouring
  calendar days): neighbouring days are not independent, plain tests would be
  far too sure (test of 2026-12-07, AN-01),
* below MIN_DAYS days in common a method does not answer.

The discovery tests many pairs and controls the false discovery rate
(Benjamini-Hochberg); a finding must also point the same way in the first
and the second half of the data. Findings are hypotheses, not results.
"""

from __future__ import annotations

import math
import warnings
from itertools import combinations, permutations

from .model import fit, lagged

MIN_DAYS = 60  # below, a single question about two values is not answered (test of 2026-12-07, AN-02, AN-14)
FEW_DAYS = 90  # below, an answer comes with "few days, uncertain"
DISCOVER_DAYS = 90  # a value takes part in the discovery with at least this many days (AN-01, AN-14)
TREND_MIN_DAYS = 30  # a trend of one value over the last 30 days or more
MIN_GROUP_DAYS = 10
MIN_HALF_DAYS = 15
TWIN_R = 0.9  # values that move this closely in step on the same day are one finding (request, 2026-12-09
MAX_FINDINGS = 2000  # stored; the page decides what to show
MIN_CHANGES = 0.2  # a value that changes from one known day to the next on fewer days is a step (a baseline)


def _number(value):
    if value is None:
        return None
    value = float(value)
    return value if math.isfinite(value) else None


def association(frame, x: str, y: str, lag: int, adjust: bool = True, controls: dict | None = None) -> dict:
    """How strongly Y moves with X from ``lag`` days before, given X on the days in between: the partial
    correlation (-1 to 1) with its 95 % range (ADR-0165)."""
    if x not in frame or y not in frame:
        return {"lag": lag, "reason": "no_data"}
    found = lagged(frame, x, y, lag, controls=controls, adjust=adjust)
    if isinstance(found, str):
        return {"lag": lag, "reason": found}
    plain = frame[y].corr(frame[x].shift(lag))
    return {
        "lag": lag,
        "effect": found.r,
        "low": found.r_low,
        "high": found.r_high,
        "p": found.p,
        "n": found.n,
        "r": _number(plain),
    }


def holm(results: list[dict]) -> None:
    """Holm's correction over the delays of one question (AN-02): ``p_adjusted``, and ``clear`` when it holds
    at 5 %, and ``few_days`` below FEW_DAYS. In place."""
    tested = sorted((r for r in results if "p" in r), key=lambda r: r["p"])
    m, running = len(tested), 0.0
    for i, r in enumerate(tested):
        running = max(running, min(1.0, (m - i) * r["p"]))
        r["p_adjusted"] = running
        r["clear"] = running < 0.05
    for r in results:
        if "n" in r:
            r["few_days"] = r["n"] < FEW_DAYS


def compare(frame, x: str, y: str, lag: int, threshold: float, adjust: bool = True) -> dict:
    """Y on days whose X (``lag`` days before) is above the threshold versus
    the other days; the difference in Y's unit, adjusted for trend and weekday."""
    import pandas as pd

    if x not in frame or y not in frame:
        return {"reason": "no_data"}
    shifted = frame[x].shift(lag)
    group = (shifted > threshold).astype(float).where(shifted.notna())
    both = pd.concat({"y": frame[y], "g": group}, axis=1).dropna()
    with_days, without_days = both[both["g"] == 1]["y"], both[both["g"] == 0]["y"]
    summary = {
        "with": {"n": len(with_days), "mean": _number(with_days.mean()) if len(with_days) else None},
        "without": {"n": len(without_days), "mean": _number(without_days.mean()) if len(without_days) else None},
    }
    if len(with_days) < MIN_GROUP_DAYS or len(without_days) < MIN_GROUP_DAYS:
        return {**summary, "reason": "too_few_days_per_group"}
    found = fit(frame[y], group, adjust=adjust)
    if isinstance(found, str):
        return {**summary, "reason": found}
    return {
        **summary,
        "difference": found.coefficient,
        "low": found.low,
        "high": found.high,
        "p": found.p,
        "n": found.n,
        "few_days": found.n < FEW_DAYS,
    }


def deviation(frame, window: int):
    """Every feature as its deviation from the person's own normal value: the
    median of the ``window`` days before (at least half of them known). Yes/no
    features stay as they are. ``window`` 0 leaves the frame unchanged."""
    if not window or frame.empty:
        return frame
    result = frame.copy()
    for column in frame.columns:
        known = frame[column].dropna()
        if known.isin([0.0, 1.0]).all():
            continue
        normal = frame[column].shift(1).rolling(window, min_periods=max(2, window // 2)).median()
        result[column] = frame[column] - normal
    return result


def _halves_agree(frame, x: str, y: str, lag: int, sign: float) -> bool:
    """The same model on the first and on the second half of the days gives the same direction (ADR-0165; the
    plain correlation of each half was ruled by a shared trend)."""
    import pandas as pd

    both = pd.concat({"y": frame[y], "x": frame[x].shift(lag)}, axis=1).dropna()
    if len(both) < 2 * MIN_HALF_DAYS:
        return False
    middle = both.index[len(both) // 2]
    for part in (frame.loc[: middle - pd.Timedelta(days=1)], frame.loc[middle:]):
        found = lagged(part, x, y, lag, min_days=MIN_HALF_DAYS)
        if isinstance(found, str) or found.t * sign <= 0:
            return False
    return True


def changes_often(series) -> bool:
    """False for a step: a value that stays the same over long stretches
    (a baseline, an estimate updated now and then, like VO2max). Its few
    steps line up with anything that has a trend, which is no connection."""
    known = series.dropna()
    if len(known) < 2:
        return False
    return (known.diff().iloc[1:] != 0).mean() >= MIN_CHANGES


def twins(frame, codes) -> list:
    """Pairs of values that move in step on the same day (r >= TWIN_R on the days with both): [x, y, r]."""
    if len(codes) < 2:
        return []
    found = frame[sorted(codes)].corr(min_periods=DISCOVER_DAYS)
    return [
        [x, y, round(float(found.loc[x, y]), 3)] for x, y in combinations(sorted(codes), 2) if found.loc[x, y] >= TWIN_R
    ]


MIN_EVENT_DAYS = 10  # a rare event (headache, alcohol) takes part with at least this many days with and without it


def usable_values(series) -> bool:
    """A value that changes often enough to compare, or a rare event with enough days with and without it. The
    rule "changes on 20 % of days" alone left out headaches, alcohol and illness (review of 2026-12-12)."""
    if changes_often(series):
        return True
    known = series.dropna()
    if known.nunique() < 2 or known.nunique() > 5:
        return False
    usual = known.mode().iloc[0]
    switches = int((known.diff().iloc[1:] != 0).sum())
    # a step that stays for weeks (a baseline, VO2max) switches a few times only: no event, but a level
    return (
        switches >= MIN_EVENT_DAYS
        and int((known == usual).sum()) >= MIN_EVENT_DAYS
        and int((known != usual).sum()) >= MIN_EVENT_DAYS
    )


def simes(ps: list[float]) -> float:
    """One p for several tests of one pair (Simes 1986), valid under positive dependence of the delays."""
    ordered = sorted(ps)
    m = len(ordered)
    return min(1.0, min(m * p / (i + 1) for i, p in enumerate(ordered)))


def by_pairs(results: list[dict], q: float) -> list[dict]:
    """False discovery rate per pair, the unit the page shows (Benjamini & Bogomolov 2014): a Simes p per pair over
    its delays and directions, Benjamini-Hochberg over the pairs, then the tests of the chosen pairs at q·R/M. In
    place: ``q`` (of the pair) on the tests found; returns them."""
    from statsmodels.stats.multitest import multipletests

    groups: dict = {}
    for r in results:
        groups.setdefault(frozenset((r["x"], r["y"])), []).append(r)
    pairs = list(groups)
    if not pairs:
        return []
    pair_p = [simes([r["p"] for r in groups[k]]) for k in pairs]
    chosen, pair_q, _, _ = multipletests(pair_p, alpha=q, method="fdr_bh")
    picked = [k for k, keep in zip(pairs, chosen) if keep]
    found = []
    level = q * len(picked) / len(pairs)
    for k, pq in zip(pairs, pair_q):
        if k not in picked:
            continue
        tests = groups[k]
        inner, _, _, _ = multipletests([r["p"] for r in tests], alpha=level, method="fdr_bh")
        for r, keep in zip(tests, inner):
            if keep:
                r["q"] = float(pq)
                found.append(r)
    return found


SHRINK_MIN_TESTS = 200  # below, the spread of all tests says too little about the true effects


def tweedie(stats_: list[float]) -> list[float]:
    """The winner's curse taken out of many tests at once (Tweedie's formula; Efron 2011, J Am Stat Assoc): the
    expected true value of a test statistic t is t + d/dt log f(t), f the density of all statistics of the run,
    by a Gaussian kernel. Never turns a sign round. Simulated on 2026-12-12: the overestimate of what was found
    shrank by 30-40 %, never grew (a plain normal prior shrank real effects below their size)."""
    import numpy as np
    from scipy import stats

    t = np.asarray(stats_, dtype=float)
    density = stats.gaussian_kde(t, bw_method="scott")
    h = 1e-3
    slope = (np.log(density(t + h)) - np.log(density(t - h))) / (2 * h)
    corrected = t + slope
    return [float(c) if c * v > 0 else 0.0 for c, v in zip(corrected, t)]


def shrink(results: list[dict]) -> None:
    """In place: ``effect`` becomes the corrected strength, ``effect_raw`` keeps the estimate. The partial
    correlation on Fisher's z, its standard error from the 95 % range (which carries the autocorrelation)."""
    if len(results) < SHRINK_MIN_TESTS:
        return
    zs, ses = [], []
    for r in results:
        low, high = max(-0.999, r["low"]), min(0.999, r["high"])
        se = (math.atanh(high) - math.atanh(low)) / (2 * 1.96)
        zs.append(math.atanh(max(-0.999, min(0.999, r["effect"]))))
        ses.append(se if se > 0 else 1.0)
    corrected = tweedie([z / se for z, se in zip(zs, ses)])
    for r, c, se in zip(results, corrected, ses):
        r["effect_raw"] = r["effect"]
        r["effect"] = math.tanh(c * se)


def discover(
    frame, families: dict[str, str], max_lag: int, fdr: float, prior=None, classify=None, controls=None
) -> dict:
    """Every pair that is a real question (``classify(x, y, lag)``: "skip", "expected" or "explore"; without it,
    pairs of different ``families``), on the same day (once per pair) and 1..max_lag days later in both directions,
    each delay given the days in between (model.lagged).

    Three families, each held to the false discovery rate on its own, per pair (ADR-0165):
    * backed: ``prior(x, y, lag)`` gives [(key, direction)] of connections that studies establish on the scale of
      days (ADR-0156); fixed before the data are looked at and tested one-sided in the direction of the studies
      when they agree on it (Efron 2008, separate families);
    * expected: pairs everyday life explains (a longer night, a longer time with the mask);
    * explore: everything else."""
    known = [c for c in frame.columns if frame[c].notna().sum() >= DISCOVER_DAYS and frame[c].std() > 0]
    rare = [c for c in known if not usable_values(frame[c])]
    usable = [c for c in known if c not in rare]

    def kind(x, y, lag):
        if classify is not None:
            return classify(x, y, lag)
        return "explore" if families.get(x) != families.get(y) else "skip"

    tests = [(x, y, 0) for x, y in combinations(sorted(usable), 2)]
    tests += [(x, y, lag) for lag in range(1, max_lag + 1) for x, y in permutations(sorted(usable), 2)]
    results = []
    for x, y, lag in tests:
        family = kind(x, y, lag)
        if family == "skip":
            continue
        backed = prior(x, y, lag) if prior is not None else []
        found = lagged(frame, x, y, lag, controls=controls)
        if isinstance(found, str):
            continue
        result = {
            "x": x,
            "y": y,
            "lag": lag,
            "effect": found.r,
            "low": found.r_low,
            "high": found.r_high,
            "p": found.p,
            "n": found.n,
            "family": "backed" if backed else family,
        }
        if backed:
            result["evidence"] = sorted(key for key, _direction in backed)
            directions = {direction for _key, direction in backed}
            if len(directions) == 1:
                result["p"] = found.p_one_sided(directions.pop())
        results.append(result)
    shrink(results)  # the strengths shown, not the tests (ADR-0165)
    summary = {
        "features": len(usable),
        "tested": len(results),
        "significant": 0,
        "stable": 0,
        "findings": [],
        "rarely_changing": sorted(rare),
        "twins": twins(frame, usable),
        "backed_tests": sum(1 for r in results if r["family"] == "backed"),
        "expected_tests": sum(1 for r in results if r["family"] == "expected"),
    }
    findings = []
    for family in ("backed", "expected", "explore"):
        for result in by_pairs([r for r in results if r["family"] == family], fdr):
            result["stable"] = _halves_agree(
                frame,
                result["x"],
                result["y"],
                result["lag"],
                1.0 if result.get("effect_raw", result["effect"]) > 0 else -1.0,
            )
            findings.append(result)
    findings.sort(key=lambda r: (not r["stable"], -abs(r["effect"])))
    summary.update(
        significant=len(findings), stable=sum(r["stable"] for r in findings), findings=findings[:MAX_FINDINGS]
    )
    return summary


# --- Before and after a known event, and the seasons (ADR-0165) --------------------------------------------------

EVENT_DAYS = 28  # days before and after an event: every weekday four times on each side
EVENT_MIN_DAYS = 14  # known days at least on each side
EVENT_GAP = 3  # days right before the event left out: one often starts something after a bad stretch
EVENT_REFERENCE = 60  # comparisons at other days at least, for the person's own measure


def _window_change(series, i: int, days: int, gap: int, min_days: int):
    before = series.iloc[max(0, i - gap - days) : i - gap].dropna()
    after = series.iloc[i : i + days].dropna()
    if len(before) < min_days or len(after) < min_days:
        return None
    return float(after.mean() - before.mean()), before, after


def before_after(series, day, days: int = EVENT_DAYS, gap: int = EVENT_GAP, min_days: int = EVENT_MIN_DAYS) -> dict:
    """The mean of a value in the ``days`` after a known event against the ``days`` before it (the ``gap`` days
    right before left out, against regression to the mean), measured against the person's own past: the same
    difference at every other day whose windows do not touch the event's.

    Descriptive on purpose (ADR-0165): one event in one person is one comparison. Tests with a fixed error rate gave
    9-33 % false alarms or found a real change of one standard deviation in only 14-39 % (simulations of
    2026-12-12; Turner et al. 2021). ``share``: how many of 100 other days had a difference at least as large."""
    import pandas as pd

    full = series.asfreq("D") if len(series) else series
    if not len(full):
        return {"reason": "too_few_days"}
    position = full.index.searchsorted(pd.Timestamp(day))
    found = _window_change(full, position, days, gap, min_days)
    if found is None:
        return {"reason": "too_few_days"}
    change, before, after = found
    reference = []
    for i in range(gap + days, len(full) - days + 1):
        if abs(i - position) < days + gap:
            continue
        other = _window_change(full, i, days, gap, min_days)
        if other is not None:
            reference.append(abs(other[0]))
    if len(reference) < EVENT_REFERENCE:
        return {"reason": "too_little_history", "change": change}
    share = (1 + sum(r >= abs(change) for r in reference)) / (1 + len(reference))
    return {
        "change": change,
        "before_mean": float(before.mean()),
        "after_mean": float(after.mean()),
        "before_n": len(before),
        "after_n": len(after),
        "share": share,
        "reference": len(reference),
    }


SEASON_YEARS = 2  # full years at least: a season shows in every year, a slow wandering does not
SEASON_YEAR_MIN = 60  # known days at least in each year


def season_pair(frame, x: str, y: str, span: float, days=None) -> dict:
    """Does Y follow X over the seasons (sunrise, day length, temperature)? Y on X with a straight line over the
    whole time, the weekday and AR(1) errors, on ``days`` (a boolean Series, e.g. free days). Clear only when it
    holds over all days and in every single year in the same direction (each p < 0.05): with two years, slow
    wandering gave 3-6 % false alarms and a trend none; one year alone was not enough (simulations of 2026-12-12).
    ``span``: the least range of X."""
    import pandas as pd

    if x not in frame or y not in frame:
        return {"reason": "no_data"}
    both = pd.concat({"x": frame[x], "y": frame[y]}, axis=1)
    if days is not None:
        both = both[days.reindex(both.index).fillna(False).astype(bool)]
    both = both.dropna()
    if len(both) < 2 or (both.index[-1] - both.index[0]).days < 365 * SEASON_YEARS - 1:
        return {"reason": "too_few_years", "n": len(both)}
    if float(both["x"].quantile(0.95) - both["x"].quantile(0.05)) < span:
        return {"reason": "too_little_season", "n": len(both)}
    weekday = days is None  # free days are weekend days already
    line = pd.Series((both.index - both.index[0]).days.astype(float), index=both.index)
    found = fit(
        both["y"],
        both["x"],
        controls={"time": line},
        adjust=False,
        weekday=weekday,
        min_days=SEASON_YEARS * SEASON_YEAR_MIN,
    )
    if isinstance(found, str):
        return {"reason": found}
    years = []
    start = both.index[0]
    while start + pd.Timedelta(days=364) <= both.index[-1]:
        part = both[(both.index >= start) & (both.index < start + pd.Timedelta(days=365))]
        one = fit(
            part["y"],
            part["x"],
            controls={"time": line[part.index]},
            adjust=False,
            weekday=weekday,
            min_days=SEASON_YEAR_MIN,
        )
        years.append(None if isinstance(one, str) else {"slope": one.coefficient, "p": one.p})
        start += pd.Timedelta(days=365)
    clear = bool(
        found.p < 0.05
        and len(years) >= SEASON_YEARS
        and all(v is not None and v["p"] < 0.05 and v["slope"] * found.coefficient > 0 for v in years)
    )
    return {
        "slope": found.coefficient,
        "low": found.low,
        "high": found.high,
        "p": found.p,
        "r": found.r,
        "n": found.n,
        "years": years,
        "clear": clear,
    }


# --- Methods from the field (sports science, sleep research) ------------------------------------------

HRV_SHORT = 7  # days in the rolling average (Plews et al. 2013)
HRV_MIN_SHORT = 4
BAND_SD = 1.5  # the normal range: ± 1.5 standard deviations of the 7-day averages (ADR-0165, calibrated)


UNUSUAL_SD = 2.5  # a single day this far from the baseline mean is marked as unusual (about 1 % of normal days)
# The 7-day average of a stable value lies outside its band on many days, the more, the more a day depends on
# the one before (17-44 % in the test of 2026-12-07, AN-08). A hint therefore needs the average outside on this
# many days in a row.
LASTING_DAYS = 3


def normal_range(series, window: int, log: bool = False, skip=None, cycle=None) -> dict:
    """A value as a 7-day average (Plews et al. 2012, 2013; Buchheit 2014) against the person's normal range
    from the ``window`` days before: the mean ± BAND_SD standard deviations of the 7-day averages of those days,
    the range in which the 7-day average usually lies (ADR-0165: the band of ± 0.5 daily standard deviations, the
    "smallest worthwhile change" of athletes, put a stable value "lasting outside" on 15-45 % of days; this one on
    3-6 % per side, and still finds a lasting change of one daily standard deviation in 66-91 % within three
    weeks). ``log``: computed on the logarithm (HRV), shown back in the unit. Single days more than UNUSUAL_SD from the mean
    are marked: one day outside the band is common, only the 7-day average
    says something. ``skip``: days of being ill (a boolean series, ADR-0164): they do not count for the range
    of the days after, and a day of them never gives a hint."""
    import numpy as np

    values = series.where(series > 0) if log else series
    ill = skip.reindex(series.index).fillna(False).astype(bool) if skip is not None else None
    if values.notna().sum() < window // 2 + HRV_SHORT:
        return {"reason": "too_few_days"}
    scaled = np.log(values) if log else values
    back = math.exp if log else (lambda v: v)
    adjusted = False
    if cycle is not None:
        # ``cycle``: 1 in the luteal phase (analysis.confounders.luteal): its usual shift is taken out first
        phase = cycle.reindex(series.index)
        ok = scaled.notna() & phase.notna()
        if ill is not None:
            ok &= ~ill
        late, early = scaled[ok & (phase == 1)], scaled[ok & (phase == 0)]
        if len(late) >= 20 and len(early) >= 20:
            shift = float(late.mean() - early.mean())
            scaled = scaled - shift * phase.fillna(0.0)
            adjusted = True
    short = scaled.rolling(HRV_SHORT, min_periods=HRV_MIN_SHORT).mean()
    usual = scaled.where(~ill) if ill is not None else scaled
    before = usual.shift(1).rolling(window, min_periods=max(14, window // 2))
    mean, sd = before.mean(), before.std()  # of single days: for the unusual single day
    weekly = usual.rolling(HRV_SHORT, min_periods=HRV_MIN_SHORT).mean()
    spread = weekly.shift(1).rolling(window, min_periods=max(14, window // 2)).std()
    low, high = mean - BAND_SD * spread, mean + BAND_SD * spread
    days, counts = [], {"below": 0, "within": 0, "above": 0}
    run, previous = 0, None  # consecutive calendar days on the same side
    for day in scaled.index:
        value, lo, hi, m, s = short[day], low[day], high[day], mean[day], sd[day]
        if not all(map(math.isfinite, (value, lo, hi))):
            continue
        state = "below" if value < lo else ("above" if value > hi else "within")
        counts[state] += 1
        run = run + 1 if previous is not None and previous[1] == state and (day - previous[0]).days == 1 else 1
        previous = (day, state)
        daily = scaled[day]
        sick = bool(ill is not None and ill[day])
        unusual = bool(math.isfinite(daily) and s > 0 and abs(daily - m) > UNUSUAL_SD * s)
        days.append(
            {
                "day": day.date().isoformat(),
                "value": back(value),
                "low": back(lo),
                "high": back(hi),
                "daily": _number(values[day]),
                "state": state,
                "unusual": unusual,
                # outside for LASTING_DAYS days in a row: only then a hint (AN-08); never on a day of being ill
                "lasting": state != "within" and run >= LASTING_DAYS and not sick,
                "ill": sick,
            }
        )
    if not days:
        return {"reason": "too_few_days"}
    return {"days": days, "counts": counts, "latest": days[-1], "window": window, "cycle": adjusted}


def hrv_baseline(series, window: int, skip=None) -> dict:
    """The night HRV (RMSSD) against its normal range, on its logarithm."""
    return normal_range(series, window, log=True, skip=skip)


SRI_MIN_PAIRS = 7  # pairs of days 24 hours apart, both with a recorded night


def sleep_regularity(episodes, nights) -> dict:
    """Sleep Regularity Index (Phillips et al. 2017): the chance of being in
    the same state (asleep or awake) at two moments 24 hours apart, scaled to
    -100 (never) … 100 (always). ``episodes``: (start, end) as local wall-clock
    datetimes; ``nights``: the days of waking up with a recorded night. A day
    counts from noon before to noon of that day; only pairs of consecutive
    recorded days are compared."""
    from datetime import datetime, time, timedelta

    import numpy as np

    nights = sorted(set(nights))
    if len(nights) < 2:
        return {"reason": "too_few_days"}
    origin = datetime.combine(nights[0] - timedelta(days=1), time(12))
    length = ((nights[-1] - nights[0]).days + 1) * 1440
    asleep = np.zeros(length, dtype=bool)
    for start, end in episodes:
        a = max(0, int((start - origin).total_seconds() // 60))
        b = min(length, int((end - origin).total_seconds() // 60))
        if b > a:
            asleep[a:b] = True
    known = {night: (night - nights[0]).days for night in nights}
    same, months = [], {}
    for night in nights:
        nxt = night + timedelta(days=1)
        if nxt not in known:
            continue
        i = known[night] * 1440
        agree = asleep[i : i + 1440] == asleep[i + 1440 : i + 2880]
        share = float(agree.mean())
        same.append(share)
        months.setdefault(nxt.strftime("%Y-%m"), []).append(share)
    if len(same) < SRI_MIN_PAIRS:
        return {"reason": "too_few_days"}
    index = lambda shares: -100 + 200 * sum(shares) / len(shares)  # noqa: E731
    return {
        "sri": index(same),
        "pairs": len(same),
        "nights": len(nights),
        "months": [
            {"month": month, "sri": index(shares), "pairs": len(shares)}
            for month, shares in sorted(months.items())
            if len(shares) >= SRI_MIN_PAIRS
        ],
    }


def thirds(frame, x: str, y: str, lag: int) -> dict | None:
    """Y's mean (and middle half) on the days in the lower, middle and upper
    third of X (``lag`` days before): a plain picture of a connection,
    without any adjustment. None below MIN_DAYS days with both values."""
    import pandas as pd

    if x not in frame or y not in frame:
        return None
    both = pd.concat({"x": frame[x].shift(lag), "y": frame[y]}, axis=1).dropna()
    if len(both) < MIN_DAYS or both["x"].nunique() < 3:
        return None
    ranks = both["x"].rank(method="first")
    groups = pd.qcut(ranks, 3, labels=False)
    parts = []
    for g in range(3):
        rows = both[groups == g]
        parts.append(
            {
                "x_low": float(rows["x"].min()),
                "x_high": float(rows["x"].max()),
                "mean": float(rows["y"].mean()),
                "q1": float(rows["y"].quantile(0.25)),
                "q3": float(rows["y"].quantile(0.75)),
                "n": len(rows),
            }
        )
    latest = frame[x].dropna()
    result = {"parts": parts}
    if len(latest):
        value = float(latest.iloc[-1])
        result["latest"] = {
            "day": latest.index[-1].date().isoformat(),
            "value": value,
            "part": 0 if value <= parts[0]["x_high"] else (1 if value <= parts[1]["x_high"] else 2),
        }
    return result


# --- Patterns of one value over time (ADR-0023) -------------------------------------------------------

MIN_SEGMENT = 14  # days at least between two changes of level
MAX_CHANGES = 5
MAX_ACF_LAG = 35


def weekday_profile(series) -> dict | None:
    """Mean and middle half per weekday, and whether the weekdays differ more
    than chance would make them (Kruskal-Wallis test, robust against
    outliers and skewed values)."""
    from scipy.stats import kruskal

    known = series.dropna()
    if len(known) < 3 * 7:
        return None
    days = []
    groups = []
    for weekday in range(7):
        values = known[known.index.day_of_week == weekday]
        groups.append(values.to_numpy())
        days.append(
            {
                "weekday": weekday,
                "n": len(values),
                "mean": _number(values.mean()) if len(values) else None,
                "q1": _number(values.quantile(0.25)) if len(values) else None,
                "q3": _number(values.quantile(0.75)) if len(values) else None,
            }
        )
    usable = [g for g in groups if len(g) >= 3]
    p = None
    if len(usable) >= 2 and len({float(v) for g in usable for v in g}) > 1:
        p = _number(kruskal(*usable).pvalue)
    return {"days": days, "p": p, "size_means": _weekday_shrunk(groups)}


def _weekday_shrunk(groups) -> list | None:
    """The weekday means drawn towards their middle by the part chance explains (James-Stein): the spread of seven
    noisy means is never zero, even without any weekday pattern (review of 2026-12-12: 0.88 standard deviations at
    eight weeks). The range of these means is the size of a weekday pattern."""
    import numpy as np

    if any(len(g) < 2 for g in groups):
        return None
    means = np.array([float(np.mean(g)) for g in groups])
    noise = float(np.mean([np.var(g, ddof=1) / len(g) for g in groups]))
    spread = float(np.var(means, ddof=1))
    if spread <= 0:
        return [float(means.mean())] * 7
    keep = max(0.0, 1 - noise / spread)
    middle = float(means.mean())
    return [middle + keep * (m - middle) for m in means]


def month_profile(series) -> list | None:
    """Mean per calendar month, when the data covers most of a year."""
    known = series.dropna()
    if len(known) < 200 or (known.index.max() - known.index.min()).days < 330:
        return None
    rows = []
    for month in range(1, 13):
        values = known[known.index.month == month]
        rows.append({"month": month, "n": len(values), "mean": _number(values.mean()) if len(values) >= 5 else None})
    return rows


def trend(series) -> dict | None:
    """The level over time (centred 28-day average) and the straight-line
    trend per 30 days with a 95 % range robust against autocorrelation."""
    import numpy as np
    import pandas as pd

    known = series.dropna()
    if len(known) < TREND_MIN_DAYS:
        return None
    level = series.rolling(28, center=True, min_periods=14).mean()
    months = pd.Series(np.asarray((known.index - known.index[0]).days, dtype=float) / 30.0, index=known.index)
    found = fit(known, months, adjust=False, weekday=False, min_days=TREND_MIN_DAYS)  # AR(1) errors (AN-17)
    if isinstance(found, str):
        return None
    slope, low, high = found.coefficient, found.low, found.high
    return {
        "level": [[d.date().isoformat(), float(v)] for d, v in level.dropna().items()],
        "slope": slope,
        "low": low,
        "high": high,
    }


def autocorrelation(series) -> dict | None:
    """How much the value resembles itself k days earlier (k = 1..35), with
    the band within which chance alone stays (± 1.96 / √n). A peak at 7
    means a weekly rhythm."""
    known = series.dropna()
    n = len(known)
    if n < 2 * MAX_ACF_LAG:
        return None
    full = series - known.mean()
    var = float((full.dropna() ** 2).mean())
    if var == 0:
        return None
    values = []
    for lag in range(1, MAX_ACF_LAG + 1):
        pairs = (full * full.shift(lag)).dropna()
        values.append({"lag": lag, "r": float(pairs.mean() / var) if len(pairs) >= 10 else None})
    bound = 1.96 / math.sqrt(n)
    peaks = [
        v["lag"]
        for i, v in enumerate(values)
        if v["lag"] >= 2
        and v["r"] is not None
        and v["r"] > bound
        and all(values[j]["r"] is None or values[j]["r"] <= v["r"] for j in (i - 1, i + 1) if 0 <= j < len(values))
    ]
    return {"values": values, "bound": bound, "peaks": peaks[:3]}


def change_points(series) -> list:
    """Days on which the level changes lastingly (binary segmentation of the
    mean; a change must reduce the squared error by more than a penalty of
    3 · ln(n) · σ²_long-run, from the day-to-day differences and the AR(1)
    coefficient, and leave at least 14 days on each side). Hints, not proof:
    slow trends can look like steps."""
    import numpy as np

    known = series.dropna()
    values = known.to_numpy(dtype=float)
    n = len(values)
    if n < 2 * MIN_SEGMENT:
        return []
    steps = np.diff(values)
    diffs = np.abs(steps)
    sigma = float(np.median(diffs)) / (0.6745 * math.sqrt(2)) if len(diffs) else 0.0
    if sigma == 0:
        sigma = float(np.std(values)) or 1.0
    # A value that depends on the day before wanders: its long-run variance, not the day-to-day noise,
    # decides whether a step is real (test of 2026-12-07, AN-04; Beaulieu & Killick 2018). The AR(1)
    # coefficient comes from the differences, which a real step disturbs on one day only:
    # corr(Δx_t, Δx_(t-1)) = -(1 - φ) / 2.
    phi = 0.0
    if len(steps) > 20 and steps[1:].std() > 0 and steps[:-1].std() > 0:
        phi = min(max(1 + 2 * float(np.corrcoef(steps[1:], steps[:-1])[0, 1]), 0.0), 0.95)
    long_run = sigma**2 * (1 + phi) / (1 - phi) ** 2  # σ from differences is σ_marginal·√(1-φ)
    penalty = 3 * math.log(n) * long_run
    cuts = []

    def split(start, end):
        if len(cuts) >= MAX_CHANGES or end - start < 2 * MIN_SEGMENT:
            return
        part = values[start:end]
        total = ((part - part.mean()) ** 2).sum()
        cumulative, squares = np.cumsum(part), np.cumsum(part**2)
        k = np.arange(MIN_SEGMENT, len(part) - MIN_SEGMENT + 1)  # all splits at once
        left = squares[k - 1] - cumulative[k - 1] ** 2 / k
        right = (squares[-1] - squares[k - 1]) - (cumulative[-1] - cumulative[k - 1]) ** 2 / (len(part) - k)
        gains = total - left - right
        best_index = int(np.argmax(gains))
        best, at = float(gains[best_index]), int(k[best_index])
        if best <= penalty:
            return
        cuts.append(start + at)
        split(start, start + at)
        split(start + at, end)

    split(0, n)
    cuts.sort()
    bounds = [0, *cuts, n]
    result = []
    for i, cut in enumerate(cuts):
        before, after = values[bounds[i] : cut], values[cut : bounds[i + 2]]
        result.append(
            {"day": known.index[cut].date().isoformat(), "before": float(before.mean()), "after": float(after.mean())}
        )
    return result


# Thresholds for "striking" patterns on the discovery page, in standard
# deviations of the value: strict, because every value is looked at.
WEEKDAY_SIZE, WEEKDAY_P = 0.5, 0.001
CHANGE_SIZE = 1.0
TREND_SIZE = 0.8
MIN_PATTERN_DAYS = 60
MIN_WEEKDAY_DAYS = 8  # values per weekday at least (eight weeks), else a weekday pattern is chance too easily
SETTLING_DAYS = 30  # no change of level in the first days of a series: a new device, a new way of measuring
# Changes of level must exceed what the measurement itself can tell apart (ADR-0071): at the wrist, oxygen
# saturation varies by about ±2-3 points, breathing rate by about 1 per minute, and so on.
MIN_SHIFT = {
    "obs:kindly:spo2.avg": 3.0,
    "obs:kindly:spo2.min": 3.0,
    "obs:kindly:respiration.avg": 1.5,
    "obs:kindly:respiration.min": 1.5,
    "obs:kindly:respiration.max": 1.5,
    "obs:loinc:40443-4": 3.0,
    "obs:loinc:93832-4": 20 / 60,
}


def _weekly(series):
    weeks = series.dropna().resample("W-MON", label="left", closed="left").mean().dropna()
    return [[d.date().isoformat(), float(v)] for d, v in weeks.items()]


DEVICE_DAYS = 14  # no change of level this close to a change of the measuring device


def _within_sd(known, changes) -> float:
    """The spread around the level of each stretch between the changes: a change is measured against the noise,
    not against a spread that contains the change itself (review of 2026-12-12)."""
    import pandas as pd

    level = pd.Series(0.0, index=known.index)
    edges = [known.index[0], *sorted(pd.Timestamp(c["day"]) for c in changes), known.index[-1] + pd.Timedelta(days=1)]
    for first, last in zip(edges, edges[1:]):
        part = known[(known.index >= first) & (known.index < last)]
        level[part.index] = part.mean()
    return float((known - level).std())


def _around_line_sd(known) -> float:
    """The spread around a straight line through the values."""
    import numpy as np

    days = np.asarray((known.index - known.index[0]).days, dtype=float)
    if days[-1] <= 0:
        return 0.0
    slope, intercept = np.polyfit(days, known.to_numpy(dtype=float), 1)
    return float(np.std(known.to_numpy(dtype=float) - (slope * days + intercept), ddof=1))


def notable_patterns(frame, codes, device_changes=()) -> list:
    """The most striking pattern per value (weekdays, a change of level, a
    trend), each with its size in standard deviations of the value without
    that pattern, for the discovery page. Strict thresholds; descriptive,
    not adjusted. A general "rhythm" from the autocorrelation is no longer
    looked for: inert values without any rhythm showed one in 21 % (review
    of 2026-12-12); the week and the cycle have their own tests."""
    import pandas as pd

    found = []
    for code in codes:
        if code not in frame:
            continue
        series = frame[code]
        known = series.dropna()
        if len(known) < MIN_PATTERN_DAYS or not changes_often(series):
            continue
        sd = float(known.std())
        if not sd:
            continue
        options = []
        weekdays = weekday_profile(series)
        if (
            weekdays
            and weekdays["p"] is not None
            and weekdays["p"] < WEEKDAY_P
            and min(d["n"] for d in weekdays["days"]) >= MIN_WEEKDAY_DAYS
        ):
            means = [d["mean"] for d in weekdays["days"]]
            shrunk = weekdays.get("size_means")
            if None not in means and shrunk:
                size = (max(shrunk) - min(shrunk)) / sd
                if size >= WEEKDAY_SIZE:
                    order = sorted(range(7), key=lambda i: means[i])
                    weekend = set(order[:2]) == {5, 6} or set(order[-2:]) == {5, 6}  # Sa/So the two lowest or highest
                    options.append(
                        {
                            "kind": "weekday",
                            "size": size,
                            "means": means,
                            "p": weekdays["p"],
                            "weekend": bool(weekend),
                            "weekend_mean": float(known[known.index.day_of_week >= 5].mean()),
                            "weekday_mean": float(known[known.index.day_of_week < 5].mean()),
                        }
                    )
        settled = known.index[0] + pd.Timedelta(days=SETTLING_DAYS)
        changes = [
            c
            for c in change_points(series)
            if pd.Timestamp(c["day"]) >= settled
            and abs(c["after"] - c["before"]) >= MIN_SHIFT.get(code, 0)
            and not any(abs((pd.Timestamp(c["day"]) - pd.Timestamp(d)).days) <= DEVICE_DAYS for d in device_changes)
        ]
        if changes:
            biggest = max(changes, key=lambda c: abs(c["after"] - c["before"]))
            size = abs(biggest["after"] - biggest["before"]) / (_within_sd(known, changes) or sd)
            if size >= CHANGE_SIZE:
                options.append({"kind": "change", "size": size, **biggest, "weekly": _weekly(series)})
        if not changes:
            line = trend(series)
            if line and (line["low"] > 0 or line["high"] < 0):
                months = (known.index.max() - known.index.min()).days / 30.0
                size = abs(line["slope"] * months) / (_around_line_sd(known) or sd)
                if size >= TREND_SIZE:
                    options.append(
                        {
                            "kind": "trend",
                            "size": size,
                            "slope": line["slope"],
                            "months": months,
                            "weekly": _weekly(series),
                        }
                    )
        if options:
            found.append({"code": code, "sd": sd, **max(options, key=lambda o: o["size"])})
    found.sort(key=lambda f: -f["size"])
    return found


# --- Trend analysis (Mann-Kendall, corrected for autocorrelation; Sen's slope) -------------------------

TREND_MIN_POINTS = 10
TREND_MAX_DAYS = 400  # more known days than this: weekly means (the test compares every pair of points)
TREND_MIN_WEEK_DAYS = 4
MAX_LAG1 = 0.95


def _trend_points(series):
    """(the points, days since the first point, values, weekly?) of a daily series."""
    import numpy as np

    known = series.dropna()
    weekly = len(known) > TREND_MAX_DAYS
    if weekly:
        weeks = known.resample("W-MON", label="left", closed="left").agg(["mean", "count"])
        known = weeks.loc[weeks["count"] >= TREND_MIN_WEEK_DAYS, "mean"]
    if len(known) == 0:
        return known, np.array([]), np.array([]), weekly
    days = np.asarray((known.index - known.index[0]).days, dtype=float)
    return known, days, known.to_numpy(dtype=float), weekly


def trend_test(series, alpha: float = 0.05) -> dict | None:
    """Is there a monotonic trend, and how steep is it?

    The Mann-Kendall test (Mann 1945, Kendall 1975) counts for every pair of
    points whether the later one is higher or lower; it needs no normal
    distribution and is hardly moved by outliers. Neighbouring days are not
    independent, which makes the plain test far too sure. Its variance is
    therefore scaled by the effective sample size of an AR(1) process (Yue &
    Wang 2004), with the lag-1 autocorrelation of the detrended series,
    corrected for its small-sample bias (Yue et al. 2002); never below the
    plain variance. Measured on noise without a trend (test of 2026-12-07,
    AN-07): about 5 % false alarms from 90 days on, but 7-14 % over 30 days
    when a day depends strongly on the one before; trends() therefore skips
    the 30-day window for such values. The variant with significant lags only
    (Hamed & Rao 1998) gave 13-23 % on daily data.

    The slope is Sen's (1968): the median of all pairwise slopes, its range
    from the same corrected variance (Gilbert 1987). With more than 400
    known days the test runs on weekly means (weeks with at least four
    days). Slopes per 30 days."""
    import numpy as np
    from scipy import stats

    known, t, v, weekly = _trend_points(series)
    n = len(v)
    if n < TREND_MIN_POINTS or float(np.ptp(v)) == 0:
        return None
    i, j = np.triu_indices(n, 1)
    dv = v[j] - v[i]
    slopes = np.sort(dv / (t[j] - t[i]))
    slope = float(np.median(slopes))
    s = float(np.sign(dv).sum())
    _values, ties = np.unique(v, return_counts=True)
    var = (n * (n - 1) * (2 * n + 5) - float((ties * (ties - 1) * (2 * ties + 5)).sum())) / 18
    rest = v - slope * t
    rest = rest - rest.mean()
    squares = float((rest**2).sum())
    r1 = float((rest[:-1] * rest[1:]).sum()) / squares if squares else 0.0
    r1 = min(MAX_LAG1, (n * r1 + 1) / (n - 4))
    lags = np.arange(1, n)
    factor = max(1.0, 1 + 2 * float(((1 - lags / n) * r1**lags).sum())) if r1 > 0 else 1.0
    var *= factor
    z = 0.0 if s == 0 else (s - math.copysign(1, s)) / math.sqrt(var)
    p = float(2 * stats.norm.sf(abs(z)))
    spread = stats.norm.ppf(1 - alpha / 2) * math.sqrt(var)
    count = len(slopes)
    low = slopes[int(min(count - 1, max(0, math.floor((count - spread) / 2))))]
    high = slopes[int(min(count - 1, max(0, math.ceil((count + spread) / 2))))]
    intercept = float(np.median(v - slope * t))
    if weekly:  # a week's mean belongs to its middle
        intercept -= slope * 3
    span = float(t[-1] - t[0]) + (6 if weekly else 0)
    return {
        "slope": slope * 30,
        "low": float(low) * 30,
        "high": float(high) * 30,
        "p": p,
        "z": z,
        "tau": s / (n * (n - 1) / 2),
        "n": n,
        "weekly": weekly,
        "lag1": r1,
        "start": known.index[0].date().isoformat(),
        "end": (known.index[0] + np.timedelta64(int(span), "D")).date().isoformat(),
        "from": intercept,
        "to": intercept + slope * span,
        "change": slope * span,
    }


def trend_words(result: dict | None, alpha: float = 0.05) -> str:
    """rising / falling / none, from the test (not from the slope alone)."""
    if not result or result["p"] >= alpha:
        return "none"
    return "rising" if result["slope"] > 0 else "falling"


LOESS_FRACTION = 0.3


def trend_curve(series, fraction: float = LOESS_FRACTION) -> list:
    """A smooth curve through the values (LOESS: locally weighted
    regression, Cleveland 1979), robust against single outliers; each
    point of the curve is a weighted line through the nearest 30 % of the
    days. Daily points as [iso day, value]."""
    import numpy as np
    from statsmodels.nonparametric.smoothers_lowess import lowess

    known = series.dropna()
    if len(known) < TREND_MIN_POINTS:
        return []
    days = np.asarray((known.index - known.index[0]).days, dtype=float)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fitted = lowess(known.to_numpy(dtype=float), days, frac=fraction, it=2, return_sorted=False)
    return [[d.date().isoformat(), float(v)] for d, v in zip(known.index, fitted) if math.isfinite(v)]


def box_stats(values) -> dict | None:
    """The five numbers of a boxplot (Tukey 1977): quartiles, whiskers to the
    most extreme value within 1.5 × the box height, and the values outside."""
    import numpy as np

    v = np.asarray([x for x in values if x is not None and math.isfinite(x)], dtype=float)
    if len(v) == 0:
        return None
    q1, median, q3 = (float(x) for x in np.percentile(v, [25, 50, 75]))
    fence = 1.5 * (q3 - q1)
    inside = v[(v >= q1 - fence) & (v <= q3 + fence)]
    return {
        "n": int(len(v)),
        "q1": q1,
        "median": median,
        "q3": q3,
        "mean": float(v.mean()),
        "low": float(inside.min()) if len(inside) else q1,
        "high": float(inside.max()) if len(inside) else q3,
        "min": float(v.min()),
        "max": float(v.max()),
    }


MAX_BINS, MIN_BINS = 40, 6


def histogram_edges(values) -> list:
    """Bin edges for all periods together (Freedman-Diaconis, 6 to 40 bins)."""
    import numpy as np

    v = np.asarray([x for x in values if x is not None and math.isfinite(x)], dtype=float)
    if len(v) < 2 or float(np.ptp(v)) == 0:
        return []
    edges = np.histogram_bin_edges(v, bins="fd")
    if not MIN_BINS <= len(edges) - 1 <= MAX_BINS:
        edges = np.linspace(v.min(), v.max(), min(MAX_BINS, max(MIN_BINS, len(edges) - 1)) + 1)
    return [float(e) for e in edges]


TREND_WINDOWS = (30, 90, 365, 0)  # short, middle, long: the last days of the data; 0: all of it
# Over 30 days the Mann-Kendall test with its correction for autocorrelation still gave 8-14 % false alarms
# for values with a lag-1 autocorrelation of 0.6-0.9 (test of 2026-12-07, AN-07): the short window only for
# values below this.
SHORT_TREND_MAX_LAG1 = 0.5
# A striking trend changes the value over its period by at least this many
# standard deviations of the value. The person chooses one of STRIKING_SIZES
# (ADR-0027): 0.2 small, 0.5 (default) the minimally important change (about
# half an SD, Norman et al. 2003; the smallest worthwhile change in personal
# HRV monitoring, Plews et al. 2012), 0.8 large (Cohen 1988). The analysis
# keeps everything from the smallest; the pages filter by the person's choice.
STRIKING_SIZES = (0.2, 0.5, 0.8)
STRIKING_SIZE = 0.5
MAX_STRIKING = 40


def _trend_series(part, window: int) -> list:
    """What a small picture of a trend shows: the days for up to 120 days,
    weekly means beyond."""
    if window and window <= 120:
        return [[d.date().isoformat(), float(v)] for d, v in part.dropna().items()]
    return _weekly(part)


def trends(frame, codes, fdr: float, windows=TREND_WINDOWS, size: float = min(STRIKING_SIZES)) -> dict:
    """The trend test for every value that changes often enough, over each
    period (the last 30, 90 and 365 days of the data; 0 = all), with the
    false discovery rate controlled over all tests together
    (Benjamini-Hochberg). The size of a trend: its change over the period
    in standard deviations of the value (all its days). Striking: a clear
    trend of at least ``size``; per value the period where it is largest."""
    import pandas as pd
    from statsmodels.stats.multitest import multipletests

    tests, rare, looked = [], [], 0
    end = frame.index.max() if len(frame.index) else None
    for code in codes:
        if code not in frame:
            continue
        series = frame[code]
        known = series.dropna()
        if len(known) < TREND_MIN_DAYS or not float(known.std() or 0):
            continue
        if not changes_often(series):
            rare.append(code)
            continue
        looked += 1
        sd = float(known.std())
        covered = (known.index.max() - known.index.min()).days + 1
        whole = trend_test(series)
        inert = whole is not None and whole["lag1"] >= SHORT_TREND_MAX_LAG1
        for window in windows:
            if window and covered < window * 0.8:  # the data must reach back over most of the period
                continue
            if window and window <= 30 and inert:
                continue  # 30 days of a value that hangs on to yesterday say too little (AN-07)
            if not window and len(windows) > 1 and (covered <= 120 or 292 <= covered <= 400):
                continue  # "all" would be about the same as the 90 or 365 days already tested
            part = series[series.index > end - pd.Timedelta(days=window)] if window else series
            if part.notna().sum() < max(14, (window or covered) // 2):
                continue
            result = trend_test(part)
            if result is None:
                continue
            tests.append(
                {
                    "code": code,
                    "window": window,
                    **result,
                    "sd": sd,
                    "size": abs(result["change"]) / sd,
                    "series": _trend_series(part, window),
                }
            )
    striking, clear = [], set()
    if tests:
        rejected, q_values, _, _ = multipletests([t["p"] for t in tests], alpha=fdr, method="fdr_bh")
        best = {}
        for test, keep, q in zip(tests, rejected, q_values):
            test["q"] = float(q)
            test["direction"] = ("rising" if test["slope"] > 0 else "falling") if keep else "none"
            if keep:
                clear.add(test["code"])
            if keep and test["size"] >= size and test["size"] > best.get(test["code"], {}).get("size", 0):
                best[test["code"]] = test
        striking = sorted(best.values(), key=lambda t: -t["size"])[:MAX_STRIKING]
    flat = sorted({t["code"] for t in tests} - clear)
    return {
        "tested": looked,
        "tests": len(tests),
        "windows": list(windows),
        "striking": striking,
        "rising": sum(t["direction"] == "rising" for t in striking),
        "falling": sum(t["direction"] == "falling" for t in striking),
        "flat": flat,
        "rarely_changing": sorted(rare),
    }
