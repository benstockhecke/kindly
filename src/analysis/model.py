"""
The model core of the analyses (ADR-0165, layer 4): one regression for every question about two values.

Y on X with control variables, adjusted for the slow course (a bent line) and the weekday, with AR(1) errors
(feasible GLS, Prais-Winsten, iterated; the autocorrelation only from pairs of consecutive calendar days, so a gap
never joins days that are not neighbours). Interval and p from the t distribution. Calibrated in
tests/test_calibration.py (about 5 % false alarms at nominal 5 %; Turner et al. 2021 for why not Newey-West).

The strength is the partial correlation r = t / sqrt(t² + df): what X says about Y beyond the controls, read like a
correlation (-1 to 1). A slope per standard deviation was inflated when X was mostly the slow course (review of
2026-12-12: up to 4 times).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

MIN_DAYS = 60
SEASON_ONLY = 0.95  # share of X explained by the slow course and the weekday: nothing left to compare
TREND_DAYS = 75  # one more bend of the trend per this many days


@dataclass(frozen=True)
class Fit:
    coefficient: float  # in Y's unit per unit of X
    low: float
    high: float
    p: float
    n: int
    t: float
    dof: int

    @property
    def r(self) -> float:
        return _partial(self.t, self.dof)

    @property
    def r_low(self) -> float:
        se = self.coefficient / self.t if self.t else 0.0
        return _partial(self.low / se, self.dof) if se else 0.0

    @property
    def r_high(self) -> float:
        se = self.coefficient / self.t if self.t else 0.0
        return _partial(self.high / se, self.dof) if se else 0.0

    def p_one_sided(self, sign: float) -> float:
        """p for an effect in the direction of ``sign`` (+1 or -1), e.g. the direction studies give."""
        return self.p / 2 if self.t * sign > 0 else 1 - self.p / 2


def _partial(t: float, dof: int) -> float:
    return t / math.sqrt(t * t + dof) if dof > 0 else 0.0


def trend_columns(days, columns: dict) -> None:
    """Time as a piecewise linear curve with a bend every TREND_DAYS days (at least a straight line): a slow rise
    and fall over weeks would otherwise line up with anything that also drifts (Granger & Newbold 1974)."""
    import numpy as np

    span = days[-1] - days[0]
    if span <= 0:
        return
    scale = lambda v: (v - v.mean()) / v.std() if v.std() > 0 else None  # noqa: E731
    columns["trend"] = scale(days)
    for k, knot in enumerate(np.arange(days[0] + TREND_DAYS, days[-1] - TREND_DAYS / 2, TREND_DAYS)):
        bend = scale(np.clip(days - knot, 0, None))
        if bend is not None:
            columns[f"trend{k}"] = bend


def ar1(residuals, consecutive) -> float:
    """Lag-1 autocorrelation of the residuals from pairs of consecutive calendar days only."""
    import numpy as np

    first, second = residuals[1:][consecutive], residuals[:-1][consecutive]
    if len(first) < 10 or second.std() == 0:
        return 0.0
    rho = float(np.sum(first * second) / np.sum(second * second))
    return min(max(rho, 0.0), 0.95)


def prais_winsten(target, design, rho: float, consecutive):
    """Quasi-differences y_t - rho·y_(t-1) where the day before is known; a row after a gap is scaled like the
    first row (sqrt(1 - rho²))."""
    import numpy as np

    scale = math.sqrt(1 - rho * rho)
    ty, tx = scale * target, scale * design
    ty[1:] = np.where(consecutive, target[1:] - rho * target[:-1], ty[1:])
    tx[1:] = np.where(consecutive[:, None], design[1:] - rho * design[:-1], tx[1:])
    return ty, tx


def fit(
    y, x, *, controls: dict | None = None, adjust: bool = True, weekday: bool | None = None, min_days: int = MIN_DAYS
) -> Fit | str:
    """Y on X (pandas Series on a daily index) with ``controls`` ({name: Series}), adjusted for the slow course
    and the weekday (``adjust``; ``weekday`` alone when the course is the question). A reason (str) instead of a
    fit: "too_few_days", "no_variation", "only_the_season", "not_computable"."""
    import numpy as np
    import pandas as pd
    from scipy import stats

    parts = {"y": y, "x": x, **{f"c:{k}": v for k, v in (controls or {}).items()}}
    data = pd.concat(parts, axis=1).dropna()
    n = len(data)
    if n < min_days:
        return "too_few_days"
    if data["x"].std() == 0 or data["y"].std() == 0:
        return "no_variation"
    days = np.asarray((data.index - data.index[0]).days, dtype=float)
    columns = {"const": np.ones(n), "x": data["x"].to_numpy(dtype=float)}
    for name in parts:
        if name.startswith("c:") and data[name].std() > 0:
            columns[name] = data[name].to_numpy(dtype=float)
    if adjust:
        trend_columns(days, columns)
    if adjust if weekday is None else weekday:
        day = np.asarray(data.index.day_of_week)
        for d in range(1, 7):
            if (day == d).any() and (day != d).any():
                columns[f"wd{d}"] = (day == d).astype(float)
    names = list(columns)
    design = np.column_stack([columns[c] for c in names])
    target = data["y"].to_numpy(dtype=float)
    k = design.shape[1]
    if n - k < 10:
        return "too_few_days"
    if adjust and k > 2:
        # a value that is the season and nothing else (sunrise, day length): nothing left to compare day by day
        others = design[:, [j for j, c in enumerate(names) if c != "x"]]
        xs = columns["x"]
        rest = xs - others @ np.linalg.lstsq(others, xs, rcond=None)[0]
        if float(rest @ rest) <= (1 - SEASON_ONLY) * float(((xs - xs.mean()) ** 2).sum()):
            return "only_the_season"
    consecutive = np.diff(days) == 1
    try:
        beta = np.linalg.lstsq(design, target, rcond=None)[0]
        rho = 0.0
        for _ in range(3):  # Cochrane-Orcutt iterations; two or three are enough
            rho = ar1(target - design @ beta, consecutive)
            ty, tx = prais_winsten(target, design, rho, consecutive)
            beta = np.linalg.lstsq(tx, ty, rcond=None)[0]
        residuals = ty - tx @ beta
        dof = n - k - (1 if rho > 0 else 0)
        sigma2 = float(residuals @ residuals) / dof
        covariance = sigma2 * np.linalg.pinv(tx.T @ tx)
    except (ValueError, np.linalg.LinAlgError):
        return "not_computable"
    i = names.index("x")
    coefficient, se = float(beta[i]), math.sqrt(max(covariance[i, i], 0.0))
    if not se > 0:
        return "not_computable"
    t = coefficient / se
    t_crit = float(stats.t.ppf(0.975, dof))
    p = float(2 * stats.t.sf(abs(t), dof))
    low, high = coefficient - t_crit * se, coefficient + t_crit * se
    if not all(math.isfinite(v) for v in (coefficient, low, high, p)):
        return "not_computable"
    return Fit(coefficient, low, high, p, n, t, dof)


def lagged(
    frame, x: str, y: str, lag: int, *, controls: dict | None = None, adjust: bool = True, min_days: int = MIN_DAYS
) -> Fit | str:
    """Y on X from ``lag`` days before, given X on the days in between (0 … lag-1): a connection on the same day
    is not read again as one on the day before (distributed lag; review of 2026-12-12: 80 % of same-day-only
    connections were reported as "the day before" when X was more inert than Y)."""
    between = {f"{x}@{k}": frame[x].shift(k) for k in range(lag)}
    return fit(
        frame[y], frame[x].shift(lag), controls={**between, **(controls or {})}, adjust=adjust, min_days=min_days
    )
