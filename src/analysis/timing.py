"""
Patterns in time (ADR-0095), the questions people ask about themselves:
"Do I sleep longer on Fridays?", "Is my mood lower before my period?",
"Am I lower in winter?". Descriptive and strict, so that what is shown is
more than chance and more than the obvious:

* Weekday: the weekdays differ (Kruskal-Wallis, p < 0.001), with at least
  eight values per weekday, and by at least half a standard deviation.
* Season: winter (December to February) against summer (June to August),
  each with at least 20 days, in at least two years, the same direction in
  every year, and at least half a standard deviation apart. A one-off
  difference could be a trend; the same one every year is a season.
  Weather and daylight are left out: that winter is colder says nothing.
* Cycle: the five days before a period against days 6 to 12 of the cycle,
  in cycles of 21 to 40 days, at least three cycles with values in both,
  the same direction in at least 80 % of them, half a standard deviation
  apart. Mood and symptoms that change before the period are well
  described (premenstrual syndrome, and its severe form PMDD); kindly only
  shows what the person's own data say.
"""

from __future__ import annotations

from datetime import date, timedelta

MIN_SIZE = 0.5
WEEKDAY_P = 0.001
MIN_PER_WEEKDAY = 8
MIN_SEASON_DAYS = 20
MIN_YEARS = 2
MIN_CYCLES = 6  # with 3, "all three the same way" happens by chance in a quarter of the cases (AN-06)
CYCLE_AGREEMENT = 0.8
CYCLE_SHUFFLES = 199  # the cycle days moved at random: how often chance alone gives such a difference
CYCLE_FDR = 0.10  # over all values together (Benjamini-Hochberg)
BEFORE_PERIOD = 5  # days before the next period
EARLY = (6, 12)  # days of the cycle after the bleeding, before ovulation
BLEEDING = "obs:kindly:women.bleeding"
OBVIOUS = ("obs:kindly:weather.", "obs:kindly:calendar.", "obs:kindly:women.")  # season or cycle say nothing new
WINTER, SUMMER = (12, 1, 2), (6, 7, 8)
SHIFT = "obs:kindly:shift.kind"  # Zielgruppen Z9: 0 off, 1 early, 2 late, 3 night


def shift_label(number) -> str:
    from django.utils.translation import pgettext

    return {
        0: pgettext("shift", "off"),
        1: pgettext("shift", "early"),
        2: pgettext("shift", "late"),
        3: pgettext("shift", "night"),
    }.get(int(number), "")


def after_shift(number) -> str:
    """ "after an early shift", "on days off": for the sentences on shifts (request, 2026-12-09: plain words)."""
    from django.utils.translation import gettext

    return {
        0: gettext("on days off"),
        1: gettext("after an early shift"),
        2: gettext("after a late shift"),
        3: gettext("after a night shift"),
    }.get(int(number), "")


MIN_PER_SHIFT = 8


def period_starts(series) -> list[date]:
    """Starts of periods from the bleeding levels (as women/cycle.py: at least
    light bleeding after at least two days without)."""
    starts, last = [], None
    for stamp, level in series.dropna().items():
        day = stamp.date()
        if level >= 2 and (last is None or (day - last).days > 2):
            starts.append(day)
        if level >= 2:
            last = day
    return starts


def weekday(series, sd: float) -> dict | None:
    from .methods import weekday_profile

    profile = weekday_profile(series)
    if not profile or profile["p"] is None or profile["p"] >= WEEKDAY_P:
        return None
    if min(d["n"] for d in profile["days"]) < MIN_PER_WEEKDAY:
        return None
    means = [d["mean"] for d in profile["days"]]
    shrunk = profile.get("size_means")
    if None in means or not shrunk or (max(shrunk) - min(shrunk)) / sd < MIN_SIZE:
        return None
    return {
        "kind": "weekday",
        "means": means,
        "high": means.index(max(means)),
        "low": means.index(min(means)),
        "size": (max(shrunk) - min(shrunk)) / sd,
    }


def _winter(known, year):
    """December of the year before, January and February."""
    return known[
        ((known.index.year == year) & known.index.month.isin([1, 2]))
        | ((known.index.year == year - 1) & (known.index.month == 12))
    ]


def season(series, sd: float) -> dict | None:
    """Winter against summer, every year the same way round. The value is first freed of its slow trend
    (the mean over the surrounding year): a steady rise alone made "summer higher" every year (test of
    2026-12-07, AN-05; Cleveland et al. 1990). And both ways must agree: winter to summer and summer to the
    next winter; only a season turns round, a trend does not."""
    known = series.dropna()
    level = known.rolling("365D", center=True, min_periods=180).mean()
    known = (known - level).dropna()
    pairs, turns = [], []
    for year in sorted({d.year for d in known.index}):
        winter, summer, next_winter = (
            _winter(known, year),
            known[(known.index.year == year) & known.index.month.isin(SUMMER)],
            _winter(known, year + 1),
        )
        if len(summer) >= MIN_SEASON_DAYS:
            if len(winter) >= MIN_SEASON_DAYS:
                pairs.append((year, float(winter.mean()), float(summer.mean())))
                turns.append(winter.mean() > summer.mean())
            if len(next_winter) >= MIN_SEASON_DAYS:
                turns.append(next_winter.mean() > summer.mean())
    if len(pairs) < MIN_YEARS:
        return None
    signs = set(turns)
    winter = sum(w for _y, w, _s in pairs) / len(pairs)
    summer = sum(s for _y, _w, s in pairs) / len(pairs)
    sd = float(known.std()) or sd  # the spread around the person's own level, without the trend
    if len(signs) != 1 or abs(winter - summer) / sd < MIN_SIZE:
        return None
    middle = float(level.dropna().mean())  # shown in the unit, around the person's usual level
    return {
        "kind": "season",
        "winter": middle + winter,
        "summer": middle + summer,
        "years": len(pairs),
        "size": abs(winter - summer) / sd,
    }


def _cycle_rows(series, starts: list[date], shift: int | list[int] = 0) -> list[tuple[float, float]]:
    import pandas as pd

    rows = []
    for number, (start, following) in enumerate(zip(starts, starts[1:])):
        length = (following - start).days
        if not 21 <= length <= 40:
            continue
        moved = shift[number] if isinstance(shift, (list, tuple)) else shift
        # shifted (for the comparison with chance): both windows move by the same days within the cycle
        before_end = start + timedelta(days=(length - 1 + moved) % length)
        early_start = start + timedelta(days=(EARLY[0] - 1 + moved) % length)
        before = series[
            pd.Timestamp(before_end - timedelta(days=BEFORE_PERIOD - 1)) : pd.Timestamp(before_end)
        ].dropna()
        early = series[
            pd.Timestamp(early_start) : pd.Timestamp(early_start + timedelta(days=EARLY[1] - EARLY[0]))
        ].dropna()
        if len(before) >= 2 and len(early) >= 2:
            rows.append((float(before.mean()), float(early.mean())))
    return rows


def _cycle_p(series, starts, observed: float) -> float:
    """How often the difference is at least as large when the two windows are moved to other days of the
    cycle, each cycle by its own random number of days (fixed seed, so the same data give the same answer).
    One shift for all cycles gave only 16 different comparisons, and p ≤ 0.01 in 8.7 % of pure noise
    (review of 2026-12-12)."""
    import numpy as np

    rng = np.random.default_rng(20261207)
    larger = 0
    cycles = max(len(starts) - 1, 1)
    for _ in range(CYCLE_SHUFFLES):
        rows = _cycle_rows(series, starts, [int(v) for v in rng.integers(5, 21, size=cycles)])
        if rows and abs(sum(b - e for b, e in rows) / len(rows)) >= abs(observed):
            larger += 1
    return (larger + 1) / (CYCLE_SHUFFLES + 1)


def cycle(series, starts: list[date], sd: float) -> dict | None:
    rows = _cycle_rows(series, starts)
    if len(rows) < MIN_CYCLES:
        return None
    before = sum(b for b, _e in rows) / len(rows)
    early = sum(e for _b, e in rows) / len(rows)
    same = sum(1 for b, e in rows if (b - e) * (before - early) > 0)
    if same / len(rows) < CYCLE_AGREEMENT or abs(before - early) / sd < MIN_SIZE:
        return None
    return {
        "kind": "cycle",
        "before": before,
        "early": early,
        "cycles": len(rows),
        "agree": same,
        "size": abs(before - early) / sd,
        "p": _cycle_p(series, starts, before - early),
    }


def shift(series, shifts, sd: float) -> dict | None:
    """Zielgruppen Z9: the kinds of shift differ, at least eight values for each kind compared, at least half a
    standard deviation apart. A value of the night belongs to the day of waking up, so it is compared with the shift
    of the day before. Each kind against the other days with the model core (AR(1) errors, trend, weekday) and
    Bonferroni over the kinds: shifts come in blocks of days, for which Kruskal-Wallis was too sure (ADR-0165)."""
    from .features import NIGHT_CODES
    from .model import fit

    known = shifts.dropna()
    if known.empty:
        return None
    night = series.name in NIGHT_CODES or str(series.name or "").startswith(("obs:loinc:93832", "obs:kindly:sleep."))
    context = known.shift(1, freq="D") if night else known
    groups = {}
    for stamp, value in series.dropna().items():
        if stamp in context.index:
            groups.setdefault(int(context[stamp]), []).append(float(value))
    groups = {k: v for k, v in groups.items() if len(v) >= MIN_PER_SHIFT}
    if len(groups) < 2:
        return None
    kind = context.reindex(series.index)
    tested = []
    for k in groups:
        found = fit(series, (kind == k).astype(float).where(kind.notna()), min_days=2 * MIN_PER_SHIFT)
        if not isinstance(found, str):
            tested.append(found.p)
    if not tested:
        return None
    p = min(1.0, min(tested) * len(tested))
    means = {str(k): sum(v) / len(v) for k, v in groups.items()}  # text keys: the result is stored as JSON
    if p >= WEEKDAY_P or (max(means.values()) - min(means.values())) / sd < MIN_SIZE:
        return None
    return {
        "kind": "shift",
        "means": means,
        "high": max(means, key=means.get),
        "low": min(means, key=means.get),
        "size": (max(means.values()) - min(means.values())) / sd,
        "p": p,
    }


def find(raw, codes) -> list[dict]:
    """The patterns in time of every value, strongest first."""
    starts = period_starts(raw[BLEEDING]) if BLEEDING in raw else []
    found = []
    for code in codes:
        if code not in raw:
            continue
        series = raw[code]
        known = series.dropna()
        if len(known) < 56:
            continue
        sd = float(known.std())
        if not sd:
            continue
        if code.startswith(OBVIOUS):  # e.g. fewer appointments at the weekend, colder in winter
            continue
        checks = [
            weekday(series, sd),
            season(series, sd),
            cycle(series, starts, sd) if starts else None,
            shift(series, raw[SHIFT], sd) if SHIFT in raw else None,
        ]
        for item in checks:
            if item:
                found.append({"code": code, **item})
    cycles = [f for f in found if f["kind"] == "cycle"]
    if cycles:  # many values are looked at: the false discovery rate over all of them (AN-06)
        from statsmodels.stats.multitest import multipletests

        keep = multipletests([f["p"] for f in cycles], alpha=CYCLE_FDR, method="fdr_bh")[0]
        dropped = {id(f) for f, k in zip(cycles, keep) if not k}
        found = [f for f in found if id(f) not in dropped]
    found.sort(key=lambda f: -f["size"])
    return found
