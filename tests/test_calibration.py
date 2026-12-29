"""
The analyses keep their promised false alarm rates on data like a person's (test of 2026-12-07, AP 3).

Synthetic series with lag-1 autocorrelation: 0.2 (about sleep duration and steps) to 0.8 (about HRV, resting
heart rate and weight). Without any real connection, step, season or cycle, every finding is a false alarm.
Fixed seeds, so a run gives the same numbers every time; the bounds leave room for chance.
No database: the methods are pure functions.
"""

from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from analysis import methods, timing


def ar1(n, phi, rng, burn=200):
    e = rng.standard_normal(n + burn)
    x = np.empty(n + burn)
    x[0] = e[0]
    for i in range(1, n + burn):
        x[i] = phi * x[i - 1] + np.sqrt(1 - phi**2) * e[i]
    return x[burn:]


def days(n, start="2024-01-01"):
    return pd.date_range(start, periods=n, freq="D")


@pytest.mark.parametrize("n,phi", [(60, 0.6), (90, 0.2), (90, 0.6), (90, 0.8), (365, 0.8)])
def test_one_question_has_about_five_percent_false_alarms(n, phi):
    """AN-01, AN-02: with Newey-West it was 14-32 %."""
    hits = 0
    for seed in range(200):
        rng = np.random.default_rng(1000 + seed)
        frame = pd.DataFrame({"x": ar1(n, phi, rng), "y": ar1(n, phi, rng)}, index=days(n))
        hits += methods.association(frame, "x", "y", 0)["p"] < 0.05
    assert hits / 200 <= 0.08


def test_a_real_connection_is_still_found():
    found = 0
    for seed in range(60):
        rng = np.random.default_rng(5000 + seed)
        x, noise = ar1(120, 0.5, rng), ar1(120, 0.5, rng)
        frame = pd.DataFrame({"x": x, "y": 0.5 * x + np.sqrt(0.75) * noise}, index=days(120))
        found += methods.association(frame, "x", "y", 0)["p"] < 0.05
    assert found / 60 >= 0.8


def test_the_discovery_in_noise_rarely_reports_anything():
    """AN-01: before, 84 % of runs with 90 days and lag-1 autocorrelation 0.6 had a finding."""
    with_finding = 0
    runs = 25
    for seed in range(runs):
        rng = np.random.default_rng(7000 + seed)
        frame = pd.DataFrame({f"f{j}": ar1(90, 0.6, rng) for j in range(6)}, index=days(90))
        with_finding += methods.discover(frame, {c: c for c in frame.columns}, 1, 0.10)["significant"] > 0
    assert with_finding / runs <= 0.25


def test_the_discovery_needs_ninety_days():
    rng = np.random.default_rng(1)
    frame = pd.DataFrame({"a": ar1(80, 0.3, rng), "b": ar1(80, 0.3, rng)}, index=days(80))
    assert methods.discover(frame, {"a": "a", "b": "b"}, 1, 0.10)["features"] == 0


def test_delays_of_one_question_are_corrected_together():
    rows = [{"p": 0.02, "n": 70}, {"p": 0.03, "n": 70}, {"p": 0.5, "n": 70}, {"reason": "too_few_days"}]
    methods.holm(rows)
    assert [r.get("clear") for r in rows] == [False, False, False, None]
    assert rows[0]["few_days"] is True


@pytest.mark.parametrize("phi", [0.3, 0.6])
def test_a_wandering_value_is_no_level_change_but_a_real_step_is(phi):
    """AN-04: before, nearly every autocorrelated series had a "level change"."""
    false = found = 0
    for seed in range(100):
        rng = np.random.default_rng(300 + seed)
        series = ar1(365, phi, rng)
        false += bool(methods.change_points(pd.Series(series, index=days(365))))
        series[182:] += 1.5
        found += bool(methods.change_points(pd.Series(series, index=days(365))))
    assert false / 100 <= 0.05 and found / 100 >= 0.8


def _season_series(seed, trend, amplitude):
    rng = np.random.default_rng(900 + seed)
    index = pd.date_range("2022-01-01", "2024-12-31")
    t = np.arange(len(index))
    values = ar1(len(index), 0.5, rng) + trend * t / 365 + amplitude * np.cos(2 * np.pi * (t - 15) / 365.25)
    series = pd.Series(values, index=index)
    return timing.season(series, float(series.std()))


def test_a_steady_trend_is_no_season_but_a_season_with_a_trend_is():
    """AN-05: a rise of one standard deviation a year made "summer higher" every year."""
    assert sum(_season_series(s, 1.0, 0) is not None for s in range(50)) <= 1
    assert sum(_season_series(s, 0.8, 0.4) is not None for s in range(50)) >= 30
    season = _season_series(0, 0.0, 0.6)
    assert season and season["winter"] > season["summer"]  # cosine peaks in mid-January


def test_the_cycle_needs_six_cycles_and_passes_a_comparison_with_chance():
    """AN-06."""
    alarms = 0
    for seed in range(100):
        rng = np.random.default_rng(40 + seed)
        index = days(180)
        starts, day = [], date(2024, 1, 3)
        while day < index[-1].date():
            starts.append(day)
            day += timedelta(days=int(rng.integers(26, 31)))
        series = pd.Series(ar1(180, 0.6, rng), index=index)
        found = timing.cycle(series, starts, float(series.std()))
        alarms += found is not None and found["p"] < 0.05
    assert alarms / 100 <= 0.05
    assert (
        timing.cycle(
            pd.Series(ar1(100, 0.3, np.random.default_rng(1)), index=days(100)),
            [date(2024, 1, 3) + timedelta(days=28 * k) for k in range(4)],
            1.0,
        )
        is None
    )


def test_the_short_trend_window_is_left_out_for_inert_values():
    """AN-07."""
    rng = np.random.default_rng(3)
    frame = pd.DataFrame({"inert": ar1(200, 0.9, rng), "lively": ar1(200, 0.1, rng)}, index=days(200))
    tests = methods.trends(frame, ["inert", "lively"], 0.1, windows=(30, 90))
    assert tests["tests"] == 3  # 90 days for both, 30 days only for the lively one


def test_a_stable_person_rarely_gets_the_recovery_hint():
    """AN-08: one value outside its band on 29 % of the days; the hint needs two, for three days in a row."""
    hint_days = total = 0
    for seed in range(30):
        rng = np.random.default_rng(50 + seed)
        results = [methods.normal_range(pd.Series(50 + 5 * ar1(365, 0.3, rng), index=days(365)), 60) for _ in range(3)]
        by_day = {}
        for result, worse in zip(results, ("below", "above", "below")):
            for d in result["days"]:
                by_day.setdefault(d["day"], []).append(d["state"] == worse and d["lasting"])
        total += len(by_day)
        hint_days += sum(sum(flags) >= 2 for flags in by_day.values())
    assert hint_days / total <= 0.05


# --- Review of 2026-12-12 (ADR-0165) ----------------------------------------------------------------------------


def test_a_connection_on_the_same_day_is_not_read_as_one_on_the_day_before():
    """The review found 67-94 % (my recount: 80 %) "X the day before" when only X and Y of the same day go together
    and X is more inert than Y. Each delay is now estimated given the days in between."""
    hits = 0
    for seed in range(150):
        rng = np.random.default_rng(9100 + seed)
        x = ar1(180, 0.85, rng)
        frame = pd.DataFrame({"x": x, "y": 0.4 * x + ar1(180, 0.2, rng)}, index=days(180))
        hits += methods.association(frame, "x", "y", 1)["p"] < 0.05
    assert hits / 150 <= 0.09


def test_a_real_connection_on_the_day_before_is_still_found():
    found = 0
    for seed in range(60):
        rng = np.random.default_rng(9300 + seed)
        x = ar1(181, 0.5, rng)
        frame = pd.DataFrame({"x": x[1:], "y": 0.4 * x[:-1] + ar1(180, 0.3, rng)}, index=days(180))
        found += methods.association(frame, "x", "y", 1)["p"] < 0.05
    assert found / 60 >= 0.8


def test_the_strength_is_a_partial_correlation_not_an_inflated_slope():
    """With X mostly the season, the old strength per standard deviation came out 0.65-1.14 for a true 0.29."""
    effects = []
    for seed in range(30):
        rng = np.random.default_rng(9500 + seed)
        t = np.arange(365)
        daily = ar1(365, 0.3, rng)
        x = 3 * np.sin(2 * np.pi * t / 365) + daily
        y = 0.3 * daily + ar1(365, 0.3, rng)
        effects.append(methods.association(pd.DataFrame({"x": x, "y": y}, index=days(365)), "x", "y", 0)["effect"])
    assert 0.18 <= float(np.mean(effects)) <= 0.38
    assert max(abs(e) for e in effects) < 1


def test_illness_does_not_make_two_values_look_connected():
    """Two values moved only by illness: 35-57 % false alarms before; the days of being ill and around them are now
    left out (analysis.confounders)."""
    from analysis.confounders import SICK, without_illness

    hits = 0
    for seed in range(150):
        rng = np.random.default_rng(9700 + seed)
        sick = np.zeros(365)
        for start in rng.choice(355, 8, replace=False):
            sick[start : start + 5] = 1
        frame = pd.DataFrame(
            {
                "x": ar1(365, 0.5, rng) + 1.5 * sick,
                "y": ar1(365, 0.5, rng) - 1.5 * sick,
                SICK: np.where(sick, 1, np.nan),
            },
            index=days(365),
        )
        hits += methods.association(without_illness(frame), "x", "y", 0)["p"] < 0.05
    assert hits / 150 <= 0.08


@pytest.mark.parametrize("phi", [0.3, 0.8])
def test_a_stable_value_is_rarely_lasting_outside_its_usual_range(phi):
    """Before: 15-45 % of the days with the band of half a daily standard deviation."""
    lasting = total = 0
    for seed in range(40):
        rng = np.random.default_rng(9900 + seed)
        result = methods.normal_range(pd.Series(50 + 5 * ar1(240, phi, rng), index=days(240)), 60)
        lasting += sum(d["lasting"] and d["state"] == "above" for d in result["days"])
        total += len(result["days"])
    assert lasting / total <= 0.07


def test_a_lasting_change_leaves_the_usual_range():
    found = 0
    for seed in range(40):
        rng = np.random.default_rng(10100 + seed)
        values = 50 + 5 * ar1(240, 0.5, rng)
        values[180:] += 5  # one daily standard deviation, e.g. resting pulse
        result = methods.normal_range(pd.Series(values, index=days(240)), 60)
        found += any(
            d["lasting"] and d["state"] == "above" for d in result["days"] if "2024-06-29" <= d["day"] <= "2024-07-18"
        )
    assert found / 40 >= 0.7


def test_the_cycle_comparison_with_chance_has_honest_p_values():
    """One shift for all cycles gave only 16 different comparisons: p <= 0.01 in 8.7 % of noise."""
    small = tested = 0
    for seed in range(120):
        rng = np.random.default_rng(10300 + seed)
        index = days(360)
        starts, day = [], date(2024, 1, 3)
        while day < index[-1].date():
            starts.append(day)
            day += timedelta(days=int(rng.integers(26, 31)))
        series = pd.Series(ar1(360, 0.3, rng), index=index)
        rows = timing._cycle_rows(series, starts)
        if len(rows) < timing.MIN_CYCLES:
            continue
        observed = sum(b - e for b, e in rows) / len(rows)
        tested += 1
        small += timing._cycle_p(series, starts, observed) <= 0.01
    assert tested >= 100 and small / tested <= 0.03


def test_shifts_in_blocks_without_an_effect_are_no_pattern():
    hits = 0
    for seed in range(60):
        rng = np.random.default_rng(10500 + seed)
        index = days(240)
        kinds = np.repeat(rng.integers(0, 3, size=40), 6)[:240].astype(float)  # blocks of six days
        series = pd.Series(ar1(240, 0.7, rng), index=index, name="obs:loinc:40443-4")
        hits += timing.shift(series, pd.Series(kinds, index=index), float(series.std())) is not None
    assert hits / 60 <= 0.05


def test_a_step_of_one_noise_standard_deviation_has_about_that_size():
    """The size divided by a spread that contained the step itself: it could never pass 2, and a step of one noise
    standard deviation came out 0.89."""
    rng = np.random.default_rng(10700)
    values = ar1(300, 0.3, rng)
    values[150:] += 1.5
    found = methods.notable_patterns(pd.DataFrame({"v": values}, index=days(300)), ["v"])
    assert found and found[0]["kind"] == "change" and found[0]["size"] >= 1.3


def test_inert_values_show_no_rhythm():
    hits = 0
    for seed in range(60):
        rng = np.random.default_rng(10900 + seed)
        found = methods.notable_patterns(pd.DataFrame({"v": ar1(240, 0.8, rng)}, index=days(240)), ["v"])
        hits += any(f["kind"] == "rhythm" for f in found)
    assert hits == 0


def test_the_false_discovery_rate_holds_per_pair():
    """Benjamini & Bogomolov 2014: the share of pairs found without any connection stays near the rate chosen."""
    shares, found_pairs = [], 0
    rng = np.random.default_rng(11100)
    for _run in range(60):
        results = []
        for k in range(200):  # 200 pairs, 7 tests each (delays and directions); 15 with a real connection
            real = k < 15
            for lag in range(7):
                p = float(rng.uniform() ** (12 if real and lag == 0 else 1))
                results.append({"x": f"a{k}", "y": f"b{k}", "lag": lag, "p": p})
        pairs = {(r["x"], r["y"]) for r in methods.by_pairs(results, 0.10)}
        found_pairs += len(pairs)
        shares.append(sum(1 for x, _y in pairs if int(x[1:]) >= 15) / max(len(pairs), 1))
    # the false discovery rate is the expected share per run (Benjamini & Hochberg 1995)
    assert found_pairs and float(np.mean(shares)) <= 0.10


def test_expected_pairs_do_not_dilute_the_discovery():
    """Trivially true pairs in the same family made 48-66 % of the other findings false (review of 2026-12-12);
    they are now a family of their own."""
    rng = np.random.default_rng(11300)
    false_found = all_found = 0
    for _run in range(20):
        results = []
        for k in range(300):
            results.append({"x": f"e{k}", "y": f"f{k}", "lag": 0, "p": 1e-6, "family": "expected"})
        for k in range(400):
            real = k < 10
            results.append({"x": f"a{k}", "y": f"b{k}", "lag": 0, "p": float(rng.uniform() ** (10 if real else 1))})
        explore = methods.by_pairs([r for r in results if r.get("family") != "expected"], 0.10)
        all_found += len(explore)
        false_found += sum(1 for r in explore if int(r["x"][1:]) >= 10)
    assert all_found and false_found / all_found <= 0.12


def test_rare_events_take_part_but_a_constant_does_not():
    rng = np.random.default_rng(11500)
    headache = pd.Series((rng.uniform(size=200) < 0.12).astype(float), index=days(200))  # on about 24 days
    assert not methods.changes_often(headache) and methods.usable_values(headache)
    assert not methods.usable_values(pd.Series(1.0, index=days(200)))
    almost = pd.Series(0.0, index=days(200))
    almost.iloc[:4] = 1  # four days: too few to compare
    assert not methods.usable_values(almost)


def test_pairs_follow_what_the_values_are():
    from analysis import pairs
    from analysis.features import Feature

    def f(code, family):
        return Feature(code, code, "", family, (family,), 1)

    known = {
        c: f(c, fam)
        for c, fam in (
            ("obs:loinc:40443-4", "vitals"),
            ("obs:kindly:hrv.night_rmssd", "vitals"),
            ("obs:loinc:8480-6", "vitals"),
            ("obs:loinc:8310-5", "vitals"),
            ("obs:kindly:sleep.hr_avg", "sleep"),
            ("obs:kindly:sleepdiary.quality", "sleep"),
            ("obs:loinc:93832-4", "sleep"),
            ("obs:kindly:mind.mood", "mind"),
            ("obs:kindly:mind.energy", "mind"),
            ("obs:kindly:mind.activities_done", "mind"),
            ("obs:kindly:mind.rested", "mind"),
            ("obs:kindly:soreness.max", "training"),
            ("obs:kindly:training.load", "training"),
            ("obs:kindly:nutrition.alcohol", "nutrition"),
            ("obs:kindly:alcohol.grams", "consumption"),
            ("obs:kindly:weather.temp_max", "environment"),
        )
    }

    def kind(x, y, lag=0):
        return pairs.classify(known, f"obs:{x}", f"obs:{y}", lag)

    # independent measurements of one area are a question now
    assert kind("loinc:8480-6", "loinc:40443-4") == "explore"  # blood pressure and resting pulse
    assert kind("loinc:8310-5", "loinc:40443-4") == "explore"  # body temperature and resting pulse
    assert kind("kindly:training.load", "kindly:soreness.max", 1) == "explore"
    assert kind("kindly:mind.activities_done", "kindly:mind.mood") == "explore"
    assert kind("kindly:sleepdiary.quality", "loinc:93832-4") == "explore"  # what one felt, what the watch measured
    # one measurement, one signal, one thing twice: not
    assert kind("kindly:hrv.night_rmssd", "loinc:40443-4") == "skip"
    assert kind("kindly:mind.mood", "kindly:mind.energy") == "skip"
    assert kind("kindly:sleep.hr_avg", "loinc:40443-4") == "skip"  # same sensor, same night
    assert kind("kindly:sleep.hr_avg", "loinc:40443-4", 1) == "explore"  # a day later is a question
    assert kind("kindly:nutrition.alcohol", "kindly:alcohol.grams", 1) == "skip"
    assert kind("kindly:mind.rested", "kindly:sleepdiary.quality") == "skip"
    # the weather only as a trigger
    assert kind("kindly:weather.temp_max", "loinc:93832-4", 1) == "explore"
    assert kind("loinc:93832-4", "kindly:weather.temp_max", 1) == "skip"


@pytest.mark.parametrize("phi", [0.3, 0.8])
def test_before_and_after_rarely_calls_an_ordinary_stretch_unusual(phi):
    """Descriptive, measured against the person's own past: no fixed error rate is promised, but with a year of data
    a value without any change lies in the outer 5 % of its own differences in about 7 % of cases."""
    rare = tested = 0
    for seed in range(150):
        rng = np.random.default_rng(12100 + seed)
        series = pd.Series(ar1(365, phi, rng), index=days(365))
        found = methods.before_after(series, days(365)[300].date())
        if "share" in found:
            tested += 1
            rare += found["share"] <= 0.05
    assert tested == 150 and rare / tested <= 0.10


def test_before_and_after_sees_a_clear_change():
    seen = 0
    for seed in range(60):
        rng = np.random.default_rng(12300 + seed)
        values = ar1(365, 0.5, rng)
        values[300:] += 2.0
        found = methods.before_after(pd.Series(values, index=days(365)), days(365)[300].date())
        seen += found["share"] <= 0.05
    assert seen / 60 >= 0.8


def _sunrise(n, start="2024-03-01"):
    index = days(n, start)
    return pd.Series(6.6 - 1.7 * np.cos(2 * np.pi * (index.day_of_year.to_numpy() + 10) / 365.25), index=index)


def test_a_slow_drift_is_no_season_but_a_season_is():
    """One year was not enough: a slow wandering looked like a season in 30-60 %, a trend in up to 92 %. Two years,
    each on its own the same way: 3-6 % and 0 % (simulations of 2026-12-12)."""
    drift = trend = real = 0
    runs = 150
    for seed in range(runs):
        rng = np.random.default_rng(12500 + seed)
        x = _sunrise(730)
        values = {
            "drift": np.cumsum(rng.normal(0, 0.08, 730)) + ar1(730, 0.4, rng),
            "trend": np.linspace(0, 1.5, 730) + ar1(730, 0.4, rng),
            "real": 0.35 * (x.to_numpy() - x.mean()) + 0.6 * ar1(730, 0.4, rng),
        }
        frame = pd.DataFrame({"x": x, **values}, index=x.index)
        drift += methods.season_pair(frame, "x", "drift", 1.0).get("clear", False)
        trend += methods.season_pair(frame, "x", "trend", 1.0).get("clear", False)
        real += methods.season_pair(frame, "x", "real", 1.0).get("clear", False)
    assert drift / runs <= 0.10 and trend / runs <= 0.03 and real / runs >= 0.9


def test_a_season_needs_two_years():
    x = _sunrise(400)
    frame = pd.DataFrame({"x": x, "y": 0.5 * x}, index=x.index)
    assert methods.season_pair(frame, "x", "y", 1.0)["reason"] == "too_few_years"


def test_found_strengths_are_less_overestimated():
    """The winner's curse: what passes the test was overestimated by about 0.13; Tweedie's formula takes 30-40 % of
    that out and never adds to it."""
    from scipy import stats

    rng = np.random.default_rng(12700)
    raw_bias, corrected_bias = [], []
    for _run in range(40):
        true = np.where(rng.uniform(size=2000) < 0.03, rng.normal(0, 0.15, 2000), 0.0)
        se = 0.09
        z = true + rng.normal(0, se, 2000)
        r = np.tanh(z)
        results = [
            {
                "effect": float(v),
                "low": float(np.tanh(a - 1.96 * se)),
                "high": float(np.tanh(a + 1.96 * se)),
                "p": float(2 * stats.norm.sf(abs(a) / se)),
            }
            for v, a in zip(r, z)
        ]
        methods.shrink(results)
        found = [i for i, x in enumerate(results) if x["p"] < 0.001]
        raw_bias += [abs(results[i]["effect_raw"]) - abs(np.tanh(true[i])) for i in found]
        corrected_bias += [abs(results[i]["effect"]) - abs(np.tanh(true[i])) for i in found]
    assert np.mean(raw_bias) > 0.08 and 0 <= np.mean(corrected_bias) <= 0.75 * np.mean(raw_bias)


@pytest.mark.parametrize("weeks", [8, 26])
def test_a_weekday_pattern_has_no_size_without_one(weeks):
    """The range of seven noisy means was 0.88 standard deviations at eight weeks without any pattern."""
    n = 7 * weeks
    sizes, real = [], []
    for seed in range(60):
        rng = np.random.default_rng(12900 + seed)
        index = days(n)
        values = pd.Series(ar1(n, 0.3, rng), index=index)
        shrunk = methods.weekday_profile(values)["size_means"]
        sizes.append(max(shrunk) - min(shrunk))
        shrunk = methods.weekday_profile(values + np.where(index.day_of_week >= 5, 0.6, 0.0))["size_means"]
        real.append(max(shrunk) - min(shrunk))
    assert np.mean(sizes) <= 0.2 and np.mean(real) >= 0.4


def _cycle_frame(n, rng, shift):
    """Synthetic cycles of 26-31 days; ``shift`` added to two values in the 14 days before each period."""
    from analysis.confounders import BLEEDING

    index = days(n)
    bleeding = pd.Series(0.0, index=index)
    luteal = np.zeros(n)
    day = 3
    while day < n:
        length = int(rng.integers(26, 32))
        bleeding.iloc[day : min(day + 4, n)] = 3
        if day + length < n:
            luteal[day + length - 14 : day + length] = 1
        day += length
    frame = pd.DataFrame(
        {"x": ar1(n, 0.5, rng) + shift * luteal, "y": ar1(n, 0.5, rng) + shift * luteal, BLEEDING: bleeding},
        index=index,
    )
    return frame, luteal


def test_the_cycle_does_not_make_two_values_look_connected():
    """Two values that only follow the cycle: 39 % "connected" without the cycle as a control, 6 % with it."""
    from analysis.confounders import cycle_controls

    plain = controlled = 0
    runs = 300
    for seed in range(runs):
        rng = np.random.default_rng(13100 + seed)
        frame, _luteal = _cycle_frame(240, rng, 1.0)
        plain += methods.association(frame, "x", "y", 0)["p"] < 0.05
        controlled += methods.association(frame, "x", "y", 0, controls=cycle_controls(frame))["p"] < 0.05
    assert plain / runs >= 0.3 and controlled / runs <= 0.08


def test_the_second_half_of_the_cycle_is_no_departure_from_the_usual_range():
    """Without taking the cycle into account, 87 % of the days "above the usual range" fell into its second half (a
    normal cycle looked like a departure); with it, about the share of those days, and as rarely as before."""
    from analysis.confounders import luteal

    late = above = total = 0
    for seed in range(40):
        rng = np.random.default_rng(13300 + seed)
        frame, phase = _cycle_frame(300, rng, 1.5)
        result = methods.normal_range(60 + 2 * frame["x"], 60, cycle=luteal(frame))
        assert result["cycle"] is True
        hits = [
            frame.index.get_loc(pd.Timestamp(d["day"]))
            for d in result["days"]
            if d["lasting"] and d["state"] == "above"
        ]
        late += sum(phase[i] for i in hits)
        above += len(hits)
        total += len(result["days"])
    assert above / total <= 0.07 and late / above <= 0.6


def test_parts_of_the_running_day_are_left_out():
    """AN-09: sources whose day summaries grow during the day, and values that add up."""
    from analysis import features

    today = date(2026, 12, 7)
    for mapper, code in (
        ("polar/activities@1", "loinc:41950-7"),
        ("garmin/hydration@1", "kindly:hydration.intake"),
        ("habitify/habits@1", "kindly:habits.kept"),
    ):
        assert features.running({"day": today, "mapper": mapper, "concept_id": code}, today)
        assert not features.running({"day": today - timedelta(days=1), "mapper": mapper, "concept_id": code}, today)
    # a finished training is complete
    assert not features.running(
        {"day": today, "mapper": "hevy/workouts@1", "concept_id": "kindly:training.duration"}, today
    )


def test_a_finding_is_said_without_arrow_or_mostly():
    """AN-15."""
    from django.template.loader import render_to_string

    text = render_to_string(
        "analysis/_sentence.html",
        {
            "f": {
                "first": "A",
                "first_word": "higher",
                "second": "B",
                "second_word": "lower",
                "when": "on the next day",
                "share": 60,
            }
        },
    )
    assert "→" not in text and "mostly" not in text and "60" in text
