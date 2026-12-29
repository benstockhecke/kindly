"""
Patterns in time (ADR-0095) on synthetic series: weekday, season, cycle,
and nothing where there is only noise or the obvious.
"""

import numpy as np
import pandas as pd

from analysis import timing


def frame(days=800, seed=1):
    rng = np.random.default_rng(seed)
    index = pd.date_range("2024-01-01", periods=days, freq="D")
    data = pd.DataFrame(index=index)
    data["obs:loinc:93832-4"] = 7 + rng.normal(0, 0.4, days) + np.where(index.dayofweek == 4, 1.0, 0.0)  # Fridays
    winter = index.month.isin([12, 1, 2])
    data["obs:kindly:mind.mood"] = 60 + rng.normal(0, 5, days) - np.where(winter, 12, 0)
    data["obs:kindly:weather.temp_mean"] = 12 + rng.normal(0, 2, days) - np.where(winter, 10, 0)  # obvious
    data["obs:kindly:mind.energy"] = 50 + rng.normal(0, 5, days)  # noise only
    bleeding = np.zeros(days)
    pain = 10 + rng.normal(0, 3, days)
    for start in range(10, days - 30, 28):
        bleeding[start : start + 4] = 3
        pain[start - 5 : start] += 15  # higher before each period
    data["obs:kindly:women.bleeding"] = np.where(bleeding > 0, bleeding, np.nan)
    data["obs:kindly:body.pain"] = pain
    return data


def test_weekday_season_and_cycle_are_found_noise_and_the_obvious_are_not():
    data = frame()
    found = {(f["code"], f["kind"]): f for f in timing.find(data, list(data.columns))}
    friday = found[("obs:loinc:93832-4", "weekday")]
    assert friday["high"] == 4
    winter = found[("obs:kindly:mind.mood", "season")]
    assert winter["winter"] < winter["summer"] and winter["years"] >= 2
    cycle = found[("obs:kindly:body.pain", "cycle")]
    assert cycle["before"] > cycle["early"] and cycle["cycles"] >= 3
    assert not any(code == "obs:kindly:mind.energy" for code, _k in found)
    assert not any(code.startswith("obs:kindly:weather.") for code, _k in found)


def test_one_winter_is_not_a_season():
    data = frame(days=400)
    found = {(f["code"], f["kind"]) for f in timing.find(data, list(data.columns))}
    assert ("obs:kindly:mind.mood", "season") not in found
