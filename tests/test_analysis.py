"""
The analysis engine (ADR-0017): features, methods, recipes, orders, worker,
isolation. All data is synthetic; the statistics are checked on data with a
planted connection.
"""

from datetime import UTC, date, timedelta

import numpy as np
import pandas as pd
import pytest
from django.db import ProgrammingError, transaction
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from analysis import engine, methods
from analysis.features import compute
from analysis.models import AnalysisRun, FeatureValue
from conftest import PASSWORD, analyses_page, analysis_result, db_role, login
from core.rls import ensure_subject, subject_context
from health.mapping import map_pending
from sources.models import RawRecord
from sources.sync import payload_hash

pytestmark = pytest.mark.django_db


def planted(days=240, seed=7):
    """x drives y one day later; z is noise; a weekly rhythm and a trend run
    through y and z (the methods must not mistake them for a connection)."""
    rng = np.random.default_rng(seed)
    index = pd.date_range("2026-01-01", periods=days, freq="D")
    x = rng.normal(size=days)
    weekly = np.where(index.day_of_week >= 5, 1.0, 0.0)
    trend = np.linspace(0, 1.5, days)
    y = 0.6 * np.roll(x, 1) + weekly + trend + rng.normal(scale=0.8, size=days)
    y[0] = np.nan
    z = weekly + trend + rng.normal(size=days)
    return pd.DataFrame({"x": x, "y": y, "z": z}, index=index)


# --- Methods ----------------------------------------------------------------------------------------


def test_association_finds_the_delay():
    frame = planted()
    same_day = methods.association(frame, "x", "y", 0)
    next_day = methods.association(frame, "x", "y", 1)
    assert next_day["effect"] > 0.4 and next_day["p"] < 0.001 and next_day["low"] > 0
    assert abs(same_day["effect"]) < 0.2
    assert next_day["n"] == 239


def test_trend_and_weekday_do_not_count_as_a_connection():
    frame = planted()
    plain = frame["y"].corr(frame["z"])
    adjusted = methods.association(frame, "z", "y", 0)
    assert plain > 0.3  # the shared rhythm alone makes them look connected
    assert adjusted["low"] < 0 < adjusted["high"]  # adjusted: nothing left


def test_too_few_days_give_no_answer():
    assert methods.association(planted(days=25), "x", "y", 1) == {"lag": 1, "reason": "too_few_days"}


def test_compare_groups():
    frame = planted()
    frame["train"] = (frame["x"] > 0).astype(float)
    result = methods.compare(frame, "train", "y", lag=1, threshold=0.5)
    assert result["difference"] > 0.5 and result["low"] > 0
    assert result["with"]["n"] + result["without"]["n"] == 239


def test_discovery_finds_the_planted_pair_only():
    frame = planted()
    result = methods.discover(frame, {"x": "a", "y": "b", "z": "c"}, max_lag=2, fdr=0.1)
    found = {(f["x"], f["y"], f["lag"]) for f in result["findings"]}
    assert ("x", "y", 1) in found
    assert all(f["stable"] for f in result["findings"] if (f["x"], f["y"], f["lag"]) == ("x", "y", 1))
    assert not any("z" in (f["x"], f["y"]) for f in result["findings"])
    assert result["tested"] == 3 + 2 * 6  # three pairs on the same day, six ordered pairs per delay


def test_discovery_skips_pairs_of_one_family():
    result = methods.discover(planted(), {"x": "a", "y": "a", "z": "a"}, max_lag=1, fdr=0.1)
    assert result["tested"] == 0 and result["findings"] == []


# --- Features ---------------------------------------------------------------------------------------


def test_todays_running_day_summary_is_left_out_until_the_day_is_over():
    """Garmin's day summary grows during the day: today's would drop the last
    point of every chart (e.g. 700 kcal at noon) and pull the trend down."""
    from health.models import Concept

    today = date(2026, 12, 3)
    rows = [
        {
            "concept_id": "kindly:energy.total",
            "day": d,
            "value": v,
            "source": "garmin",
            "provenance": "wearable",
            "mapper": "garmin/daily_summaries@2",
        }
        for d, v in ((today - timedelta(days=1), 2700), (today, 700))
    ]
    rows.append(
        {
            "concept_id": "kindly:training.duration",
            "day": today,
            "value": 40,
            "source": "hevy",
            "provenance": "app",
            "mapper": "hevy/workouts@1",
        }
    )
    values = compute(rows, [], Concept.objects.in_bulk(), today=today)
    assert values["obs:kindly:energy.total"] == {today - timedelta(days=1): 2700.0}
    assert values["obs:kindly:training.duration"] == {today: 40.0}  # a finished training counts today


def test_energy_balance_is_intake_minus_burned_and_its_week_needs_five_days():
    """Synthetic: intake from a food diary, energy burned from a watch."""
    from health.models import Concept

    start = date(2026, 10, 1)
    rows = []
    for i in range(8):
        day = start + timedelta(days=i)
        rows.append(
            {
                "concept_id": "kindly:energy.total",
                "day": day,
                "value": 2500,
                "source": "garmin",
                "provenance": "wearable",
                "mapper": "garmin/daily_summaries@2",
            }
        )
        if i != 2:  # no diary on the third day
            rows.append(
                {
                    "concept_id": "kindly:nutrition.energy",
                    "day": day,
                    "value": 2300 + 100 * (i % 2),
                    "source": "fddb",
                    "provenance": "app",
                    "mapper": "fddb/diary@1",
                }
            )
    values = compute(rows, [], Concept.objects.in_bulk())
    balance = values["derived:energy_balance"]
    assert balance[start] == -200.0 and balance[start + timedelta(days=1)] == -100.0
    assert start + timedelta(days=2) not in balance  # a day without both is left out, not counted as 0
    week = values["derived:energy_balance_7d"]
    assert min(week) == start + timedelta(days=5)  # first day with five of seven days (the third is missing)
    assert week[start + timedelta(days=6)] == sum(balance.get(start + timedelta(days=i), 0) for i in range(7)) / 6


def test_energy_balance_is_offered_when_both_values_exist(alice):
    from analysis.data import features_with_data
    from health.models import Observation

    with subject_context(alice.subject_id):
        assert "derived:energy_balance" not in features_with_data(alice.subject_id)
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        raw = RawRecord.objects.create(
            subject_id=alice.subject_id,
            source="fddb",
            external_account_id="acc",
            data_type="diary",
            source_key="d",
            payload={},
            payload_sha256=payload_hash({}),
            occurred_at=timezone.now(),
            first_seen_at=timezone.now(),
            last_seen_at=timezone.now(),
        )
        common = {
            "subject_id": alice.subject_id,
            "raw_record": raw,
            "source": "fddb",
            "mapper": "test@1",
            "provenance": "app",
            "tz": "Europe/Berlin",
            "day": date(2026, 10, 1),
        }
        Observation.objects.create(**common, concept_id="kindly:nutrition.energy", value=2000, original_value=2000)
    with subject_context(alice.subject_id):
        assert "derived:energy_balance" not in features_with_data(alice.subject_id)  # burned is missing
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        Observation.objects.create(**common, concept_id="kindly:energy.total", value=2500, original_value=2500)
    with subject_context(alice.subject_id):
        offered = features_with_data(alice.subject_id)
    assert {"derived:energy_balance", "derived:energy_balance_7d"} <= set(offered)


def test_features_prefer_the_reliable_source_and_never_count_a_training_twice():
    from health.models import Concept

    day = date(2026, 11, 20)
    concepts = Concept.objects.in_bulk()
    rows = [
        {"concept_id": "kindly:training.duration", "day": day, "value": 50, "source": "hevy", "provenance": "app"},
        {
            "concept_id": "kindly:training.duration",
            "day": day,
            "value": 55,
            "source": "garmin",
            "provenance": "wearable",
        },
        {
            "concept_id": "kindly:training.duration",
            "day": day,
            "value": 20,
            "source": "garmin",
            "provenance": "wearable",
        },
        {"concept_id": "loinc:40443-4", "day": day, "value": 50, "source": "garmin", "provenance": "wearable"},
        {"concept_id": "loinc:40443-4", "day": day, "value": 54, "source": "garmin", "provenance": "wearable"},
    ]
    episodes = [
        {"kind_id": "kindly:episode.training", "day": day, "start": None, "end": None, "source": "garmin"},
        {
            "kind_id": "kindly:episode.training",
            "day": day + timedelta(days=3),
            "start": None,
            "end": None,
            "source": "hevy",
        },
    ]
    values = compute(rows, episodes, concepts)
    assert values["obs:kindly:training.duration"] == {day: 75.0}  # the watch's two trainings, not Hevy's copy
    assert values["obs:loinc:40443-4"] == {day: 52.0}  # not an amount: averaged
    assert values["derived:training_day"] == {
        day: 1.0,
        day + timedelta(days=1): 0.0,
        day + timedelta(days=2): 0.0,
        day + timedelta(days=3): 1.0,
    }


def _night(day, start_hm, end_hm, kind="kindly:episode.sleep", provenance="wearable", tz="Europe/Berlin", nap=False):
    """An episode ending on ``day``; times are local Berlin times, the start
    the evening before if it is after noon."""
    from datetime import datetime
    from zoneinfo import ZoneInfo

    zone = ZoneInfo("Europe/Berlin")
    begin_day = day - timedelta(days=1) if start_hm[0] >= 12 and not nap else day
    start = datetime(begin_day.year, begin_day.month, begin_day.day, *start_hm, tzinfo=zone)
    end = datetime(day.year, day.month, day.day, *end_hm, tzinfo=zone)
    return {
        "kind_id": kind,
        "day": day,
        "start": start,
        "end": end,
        "tz": tz,
        "source": "garmin",
        "provenance": provenance,
    }


def test_sleep_times_regularity_and_cpap_share():
    from health.models import Concept

    first = date(2026, 3, 2)
    episodes = [_night(first + timedelta(days=i), (23, 0) if i % 2 else (22, 0), (7, 0)) for i in range(7)]
    # a nap the same day and a shorter, less reliable copy never count as the night
    episodes.append(_night(first, (14, 0), (14, 30), nap=True))
    episodes.append(_night(first, (23, 30), (6, 0), provenance="self"))
    # the mask: on for half of the first night, not at all in the second, the whole third night
    episodes += [
        _night(first, (22, 0), (2, 30), kind="kindly:episode.cpap", tz=""),
        _night(first + timedelta(days=2), (21, 0), (8, 0), kind="kindly:episode.cpap", tz=""),
    ]
    values = compute([], episodes, Concept.objects.in_bulk())
    assert values["derived:sleep_onset"][first] == -120
    assert values["derived:sleep_onset"][first + timedelta(days=1)] == -60
    assert values["derived:sleep_wake"][first] == 420
    irregular = values["derived:sleep_irregularity_7d"]
    assert set(irregular) == {first + timedelta(days=i) for i in range(4, 7)}  # five of seven nights needed
    assert irregular[first + timedelta(days=6)] == pytest.approx(np.std([-90, -60, -90, -60, -90, -60, -90]))
    share = values["derived:cpap_share"]
    assert share == {first: 50.0, first + timedelta(days=1): 0.0, first + timedelta(days=2): 100.0}


def test_sleep_times_over_the_change_to_summer_time():
    from health.models import Concept

    night = date(2026, 3, 29)  # clocks go forward at 02:00
    values = compute([], [_night(night, (23, 0), (7, 0))], Concept.objects.in_bulk())
    assert values["derived:sleep_onset"][night] == -60 and values["derived:sleep_wake"][night] == 420


def test_stress_while_awake_leaves_out_the_nights():
    from health.models import Concept

    day = date(2026, 6, 10)
    # 22:00-06:00 the night before, 23:00-07:00 the night after: 6 h and 1 h of sleep in the day
    episodes = [_night(day, (22, 0), (6, 0)), _night(day + timedelta(days=1), (23, 0), (7, 0))]
    rows = [
        {"concept_id": c, "day": d, "value": v, "source": "garmin", "provenance": "wearable"}
        for c, d, v in (
            ("kindly:stress.avg", day, 30.0),
            ("kindly:stress.rest_minutes", day, 600.0),
            ("kindly:stress.low_minutes", day, 600.0),
            ("kindly:stress.medium_minutes", day, 0.0),
            ("kindly:stress.high_minutes", day, 0.0),
            ("kindly:sleep.stress", day, 10.0),
            ("kindly:sleep.stress", day + timedelta(days=1), 20.0),
        )
    ]
    awake = compute(rows, episodes, Concept.objects.in_bulk())["derived:stress_awake"]
    # (30 * 1200 - 10 * 360 - 20 * 60) / (1200 - 420)
    assert awake == {day: pytest.approx((36000 - 3600 - 1200) / 780)}


def test_training_load_and_days_since():
    from health.models import Concept

    first = date(2026, 5, 1)
    rows = [
        {
            "concept_id": "kindly:training.duration",
            "day": first + timedelta(days=d),
            "value": 60,
            "source": "hevy",
            "provenance": "app",
        }
        for d in (0, 3, 7, 10)
    ]
    episodes = [
        {"kind_id": "kindly:episode.training", "day": r["day"], "start": None, "end": None, "source": "hevy"}
        for r in rows
    ]
    values = compute(rows, episodes, Concept.objects.in_bulk())
    since = values["derived:days_since_training"]
    assert [since[first + timedelta(days=d)] for d in range(11)] == [0, 1, 2, 0, 1, 2, 3, 0, 1, 2, 0]
    load = values["derived:training_load_7d"]
    assert min(load) == first + timedelta(days=6)  # the first week is incomplete
    assert load[first + timedelta(days=6)] == 120 and load[first + timedelta(days=7)] == 120
    assert load[first + timedelta(days=10)] == 120  # day 3 left the window, day 10 entered


def test_deviation_from_the_normal_value():
    frame = pd.DataFrame(
        {"v": [10.0] * 10 + [14.0], "flag": [0.0, 1.0] * 5 + [1.0]},
        index=pd.date_range("2026-01-01", periods=11, freq="D"),
    )
    result = methods.deviation(frame, 7)
    assert result["v"].iloc[-1] == 4.0 and pd.isna(result["v"].iloc[0])
    assert result["flag"].equals(frame["flag"])  # yes/no stays yes/no
    assert methods.deviation(frame, 0) is frame


def test_discovery_with_normal_value_still_finds_the_planted_pair():
    frame = methods.deviation(planted(), 28)
    result = methods.discover(frame, {"x": "a", "y": "b", "z": "c"}, max_lag=1, fdr=0.1)
    assert ("x", "y", 1) in {(f["x"], f["y"], f["lag"]) for f in result["findings"]}


def test_a_nights_cpap_values_count_for_the_day_of_waking_up():
    from health.models import Concept

    evening = date(2026, 4, 10)
    rows = [
        {
            "concept_id": "kindly:cpap.ahi",
            "day": evening,
            "value": 3.0,
            "source": "resmed",
            "provenance": "medical_device",
            "mapper": "resmed/daily@2",
        },
        {
            "concept_id": "loinc:93832-4",
            "day": evening + timedelta(days=1),
            "value": 7.0,
            "source": "garmin",
            "provenance": "wearable",
            "mapper": "garmin/sleep@1",
        },
    ]
    values = compute(rows, [], Concept.objects.in_bulk())
    assert values["obs:kindly:cpap.ahi"] == {evening + timedelta(days=1): 3.0}
    assert values["obs:loinc:93832-4"] == {evening + timedelta(days=1): 7.0}


# --- Presentation -----------------------------------------------------------------------------------


def _features():
    from analysis.data import feature_catalogue

    return feature_catalogue()


def test_timing_in_plain_words():
    from analysis.present import timing

    f = _features()
    sleep, ahi, steps, pulse = (
        f["obs:loinc:93832-4"],
        f["obs:kindly:cpap.ahi"],
        f["obs:loinc:41950-7"],
        f["obs:loinc:40443-4"],
    )
    assert timing(ahi, sleep, 0) == "in derselben Nacht"
    assert timing(steps, pulse, 0) == "am selben Tag" and timing(steps, pulse, 1) == "am nächsten Tag"
    assert timing(sleep, steps, 0) == "am Tag danach" and timing(sleep, steps, 1) == "2 Tage später"
    assert timing(steps, sleep, 1) == "in der Nacht darauf" and timing(steps, sleep, 0) == "in der Nacht davor"


def test_garmin_stress_is_a_body_reaction_of_its_own():
    from analysis.present import finding

    f = _features()
    assert f["obs:kindly:stress.avg"].family == "stress_garmin"
    same_night = finding({"x": "obs:kindly:stress.avg", "y": "obs:kindly:sleep.score", "lag": 0, "effect": -0.3}, f)
    pulse = finding({"x": "obs:kindly:stress.avg", "y": "obs:loinc:40443-4", "lag": 0, "effect": 0.5}, f)
    next_night = finding({"x": "obs:kindly:stress.avg", "y": "obs:kindly:sleep.score", "lag": 1, "effect": -0.3}, f)
    assert same_night["expected"] and pulse["expected"]
    assert next_night["expected"] and "vor Mitternacht" in next_night["why"]  # the stress day holds the evening's sleep
    assert (
        same_night["second"] == "Stressreaktion des Körpers, Tagesmittel"
    )  # the night comes first; the explanation in brackets is dropped


def test_connections_by_construction_also_with_a_delay():
    from analysis.features import constructed

    f = _features()

    def why(x, y, lag):
        return constructed(f[x], f[y], lag)

    assert "Body Battery" in str(why("obs:kindly:stress.avg", "obs:kindly:body_battery.max", 1))  # carried over
    assert why("obs:kindly:body_battery.max", "obs:kindly:stress.avg", 1)  # both ways round
    assert why("obs:kindly:body_battery.max", "obs:kindly:stress.avg", 2) is None
    assert why("obs:kindly:sleep.score", "obs:kindly:stress.avg", 1) is None  # a night, then the next day: real
    assert (
        why("obs:kindly:sleep.stress", "obs:kindly:sleep.score", 1) is None
    )  # only the stress *day* holds the evening
    assert why("derived:stress_awake", "obs:kindly:sleep.score", 1) is None  # the awake estimate leaves the nights out
    assert why("obs:loinc:41950-7", "obs:loinc:93832-4", 1) is None  # steps and the next night: of interest
    assert why("obs:loinc:41950-7", "derived:training_load_7d", 3)  # the 7-day sum contains that day
    assert why("derived:training_load_7d", "obs:loinc:41950-7", 3) is None
    assert why("obs:loinc:41950-7", "obs:kindly:sleep.need", 1)
    assert (
        why("derived:cpap_share", "obs:loinc:93832-4", 0) and why("derived:cpap_share", "obs:loinc:93832-4", 1) is None
    )


def test_trivial_connections_of_every_kind():
    from analysis.features import constructed

    f = _features()

    def why(x, y, lag):
        return constructed(f[x], f[y], lag)

    # the same wrist pulse of the same day
    assert why("derived:stress_awake", "obs:kindly:energy.active", 0)
    assert why("derived:stress_awake", "obs:kindly:energy.total", 0)
    assert why("derived:stress_awake", "obs:kindly:training.hr_zone3", 0)
    assert why("obs:kindly:energy.active", "obs:kindly:stress.high_minutes", 0)
    assert why("obs:kindly:respiration.avg", "obs:kindly:stress.avg", 0)
    # movement and Garmin's stress score on the same day, but not the day after
    assert why("obs:loinc:41950-7", "derived:stress_awake", 0)
    assert why("obs:loinc:41950-7", "derived:stress_awake", 1) is None
    assert why("obs:kindly:energy.active", "derived:stress_awake", 1) is None
    # a derived value and what it is computed from
    assert why("obs:kindly:cpap.usage", "derived:cpap_share", 0)
    assert why("obs:loinc:93832-4", "derived:sleep_irregularity_7d", 5)
    assert why("derived:sleep_irregularity_7d", "obs:loinc:93832-4", 5) is None
    # not trivial: the night and the next day's activity, the day's steps and the next night
    assert why("obs:loinc:93832-4", "obs:loinc:41950-7", 0) is None
    assert why("obs:loinc:41950-7", "obs:kindly:sleep.deep", 1) is None


def test_values_that_rarely_change_are_not_tested():
    frame = planted()
    frame["baseline"] = np.repeat([480.0, 470.0, 460.0, 450.0], 60)  # a step every two months, following the trend
    assert not methods.changes_often(frame["baseline"]) and methods.changes_often(frame["x"])
    result = methods.discover(frame, {"x": "a", "y": "b", "z": "c", "baseline": "d"}, max_lag=1, fdr=0.1)
    assert result["rarely_changing"] == ["baseline"]
    assert all("baseline" not in (r["x"], r["y"]) for r in result["findings"])


def test_discovery_page_groups_and_folds_away():
    from analysis.present import discovery

    def item(x, y, lag, effect, stable=True):
        return {
            "x": x,
            "y": y,
            "lag": lag,
            "effect": effect,
            "low": effect - 0.1,
            "high": effect + 0.1,
            "p": 0.001,
            "n": 100,
            "q": 0.01,
            "stable": stable,
        }

    result = {
        "significant": 9,
        "tested": 50,
        "findings": [
            item("obs:kindly:energy.active", "derived:training_day", 0, 0.6),  # expected (by construction)
            item("obs:loinc:41950-7", "obs:loinc:93832-4", 0, -0.3),  # steps and the night before: turned round
            item("obs:kindly:cpap.usage", "obs:loinc:93832-4", 0, 0.45),
            item("obs:kindly:cpap.usage", "obs:kindly:sleep.rem", 0, 0.4),
            item("obs:kindly:cpap.usage", "obs:kindly:sleep.score", 0, 0.35),
            item("obs:kindly:cpap.usage", "obs:kindly:sleep.deep", 0, 0.2),  # weaker: folded away
            item("obs:kindly:cpap.usage", "obs:loinc:93832-4", 1, 0.3),  # same pair, other delay: named in the numbers
            item("obs:kindly:sleep.rem", "obs:kindly:stress.avg", 1, -0.3, stable=False),  # a night, then the next day
        ],
    }
    page = discovery(result, _features())
    titles = [g["title"] for g in page["groups"]]
    assert sorted(titles) == ["Aktivität · Schlaf", "Atmung (CPAP) · Schlaf"]
    cpap = next(g for g in page["groups"] if g["title"] == "Atmung (CPAP) · Schlaf")
    # the mask is on only while one sleeps (request, 2026-12-09: the same night is obvious, the next night is a finding
    assert [(f["second"], f["when"]) for f in cpap["shown"]] == [("Schlafdauer", "in der nächsten Nacht")]
    night = next(f for f in page["obvious"] if f["second"] == "Schlafdauer")
    assert [x["name"] for x in night["follows"]] == ["Schlafbewertung"]  # computed from it, so it follows along
    assert {f["second"] for f in page["obvious"]} == {"Schlafdauer", "REM-Schlaf", "Tiefschlaf"}
    steps = next(g for g in page["groups"] if g["title"] == "Aktivität · Schlaf")["shown"][0]
    assert (steps["first"], steps["second"], steps["when"]) == ("Schlafdauer", "Schritte", "am Tag danach")
    assert steps["second_word"] == "niedriger" and steps["first_word"] == "länger"
    assert len(page["expected"]) == 1 and len(page["unstable"]) == 1


def test_hrv_against_the_normal_range():
    rng = np.random.default_rng(5)
    index = pd.date_range("2026-01-01", periods=120, freq="D")
    rmssd = pd.Series(np.exp(np.log(50) + rng.normal(scale=0.05, size=120)), index=index)
    rmssd.iloc[100:] = rmssd.iloc[100:] * 0.7  # a clear drop in the last 20 nights
    rmssd.iloc[30] = np.nan
    result = methods.hrv_baseline(rmssd, 60)
    assert result["latest"]["state"] == "below" and result["latest"]["value"] < result["latest"]["low"]
    assert result["counts"]["below"] >= 15 and result["counts"]["within"] > 0
    first = result["days"][0]
    assert first["low"] < 50 < first["high"]  # shown back in ms
    assert methods.hrv_baseline(rmssd.iloc[:30], 60) == {"reason": "too_few_days"}


def test_sleep_regularity_index():
    from datetime import datetime

    def nights(pattern, days=14):
        periods, wake_days = [], []
        for i in range(days):
            day = date(2026, 3, 2) + timedelta(days=i)
            start_hour, end_hour = pattern[i % len(pattern)]
            periods.append(
                (
                    datetime.combine(day - timedelta(days=1), datetime.min.time()) + timedelta(hours=start_hour),
                    datetime.combine(day, datetime.min.time()) + timedelta(hours=end_hour),
                )
            )
            wake_days.append(day)
        return periods, wake_days

    same = methods.sleep_regularity(*nights([(23, 7)]))
    assert same["sri"] == pytest.approx(100) and same["pairs"] == 13
    # 23-07 and 01-09 in turn: 4 of 24 hours differ between neighbouring days
    shifted = methods.sleep_regularity(*nights([(23, 7), (25, 9)]))
    assert shifted["sri"] == pytest.approx(-100 + 200 * 20 / 24)
    periods, days = nights([(23, 7)])
    gaps = methods.sleep_regularity(periods[::2], days[::2])  # no two recorded days in a row
    assert gaps == {"reason": "too_few_days"}


def test_sleep_periods_in_local_time():
    from datetime import datetime

    from analysis.features import SLEEP, sleep_periods

    episode = {
        "kind_id": SLEEP,
        "day": date(2026, 7, 2),
        "provenance": "device",
        "tz": "Europe/Berlin",
        "start": datetime(2026, 7, 1, 21, 0, tzinfo=UTC),
        "end": datetime(2026, 7, 2, 5, 0, tzinfo=UTC),
    }
    periods, wake_days = sleep_periods([episode])
    assert periods == [(datetime(2026, 7, 1, 23, 0), datetime(2026, 7, 2, 7, 0))] and wake_days == [date(2026, 7, 2)]


def test_thirds_show_the_planted_connection():
    frame = planted()
    parts = methods.thirds(frame, "x", "y", 1)
    means = [p["mean"] for p in parts["parts"]]
    assert means[0] < means[1] < means[2] and sum(p["n"] for p in parts["parts"]) == 239
    assert parts["latest"]["value"] == pytest.approx(frame["x"].iloc[-1])
    assert methods.thirds(frame.iloc[:20], "x", "y", 1) is None


def test_dot_chart_only_when_it_points_the_way_of_the_connection():
    from analysis.present import dotplot

    features = _features()
    parts = methods.thirds(
        planted().rename(columns={"x": "obs:kindly:cpap.usage", "y": "obs:kindly:sleep.rem"}),
        "obs:kindly:cpap.usage",
        "obs:kindly:sleep.rem",
        1,
    )
    item = {"first_code": "obs:kindly:cpap.usage", "second_code": "obs:kindly:sleep.rem", "effect": 0.5}
    picture = dotplot(parts, item, features)
    assert [d["name"] for d in picture["dots"]] == ["niedrig", "mittel", "hoch"]
    assert float(picture["dots"][0]["y"]) > float(picture["dots"][2]["y"])  # higher mean, higher dot (smaller y)
    assert "," not in picture["dots"][0]["y"]  # SVG needs a decimal point
    assert picture["dots"][0]["range"].startswith("bis ") and picture["dots"][2]["range"].startswith("ab ")
    assert dotplot(parts, {**item, "effect": -0.5}, features) is None


# --- Orders, worker, pages --------------------------------------------------------------------------


@pytest.fixture
def alice(make_user):
    user = make_user("alice@example.com")
    ensure_subject(user.subject_id)
    return user


@pytest.fixture
def bob(make_user):
    user = make_user("bob@example.com")
    ensure_subject(user.subject_id)
    return user


def synthetic_days(user, days=100):
    """Resting pulse and CPAP's AHI on many days, the AHI a little higher in
    the night after a day with a higher pulse (ResMed files the night under
    its evening, the analysis under the morning: one day later)."""
    rng = np.random.default_rng(3)
    start = timezone.localdate() - timedelta(days=days)
    pulse = rng.normal(55, 4, size=days)
    with db_role("kindly_owner"), subject_context(user.subject_id):
        for i in range(days):
            day = start + timedelta(days=i)
            records = [
                (
                    "garmin",
                    "daily_summaries",
                    {"calendarDate": day.isoformat(), "heartRate": {"restingValue": round(pulse[i])}},
                ),
                (
                    "resmed",
                    "daily",
                    {
                        "therapy_day": day.isoformat(),
                        "values": {
                            "Duration": 400.0,
                            "AHI": round(2 + 0.2 * (pulse[i] - 55) + rng.normal(scale=0.3), 2),
                        },
                    },
                ),
            ]
            for source, data_type, payload in records:
                RawRecord.objects.create(
                    subject_id=user.subject_id,
                    source=source,
                    external_account_id="acc",
                    data_type=data_type,
                    source_key=f"{data_type}-{i}",
                    payload=payload,
                    payload_sha256=payload_hash(payload),
                    occurred_at=timezone.now(),
                    first_seen_at=timezone.now(),
                    last_seen_at=timezone.now(),
                )
    with db_role("kindly_worker"), subject_context(user.subject_id):
        map_pending(RawRecord.objects.all())


def client_for(email):
    client = Client()
    login(client, email)
    return client


def work():
    with db_role("kindly_worker"):
        return engine.process_runs()


def test_order_is_done_by_the_worker(alice):
    synthetic_days(alice)
    client = client_for("alice@example.com")
    assert "Entdeckt" not in analyses_page(client)  # the shell and the data; the app's own words are the app's
    form = client.get("/api/v1/analysis/recipes/association").json()
    assert "Ruhepuls" in [f["name"] for f in form["features"]] and [f["name"] for f in form["fields"]][:2] == ["x", "y"]
    assert b'id="app"' in client.get(reverse("analysis:new", args=["association"])).content
    response = client.post(
        reverse("analysis:new", args=["association"]),
        {"x": "obs:loinc:40443-4", "y": "obs:kindly:cpap.ahi", "max_lag": "1", "days": "0"},
    )
    assert response.status_code == 302
    with subject_context(alice.subject_id):
        run = AnalysisRun.objects.get(requested_by="person")
    assert run.status == "queued" and run.requested_by == "person"
    assert analysis_result(client, run.pk)["pending"] is True  # the app asks again

    assert work() == 5  # the order and the four daily analyses (the page started them)
    assert work() == 0  # nothing left
    with subject_context(alice.subject_id):
        run.refresh_from_db()
    with db_role("kindly_worker"), subject_context(alice.subject_id):
        assert FeatureValue.objects.filter(feature="obs:loinc:40443-4").count() == 100
    assert run.status == "done" and run.recipe_version == 5 and run.data_to is not None
    same_day, next_day = run.result["lags"]
    assert next_day["effect"] > 0.5 and next_day["n"] >= 95
    result = analysis_result(client, run.pk)
    assert result["pending"] is False and result["meta"].endswith("fertig") and "Deine Daten vom" in result["meta"]
    assert (
        "<strong>die Zahl der Atemaussetzer pro Stunde</strong> in der Nacht darauf öfter" in result["before"]
    )  # the AHI is a night's value, the pulse a day's
    assert "Merkmal X: Ruhepuls" in result["about"] and "<script" not in result["text"]


def test_discovery_order(alice):
    synthetic_days(alice)
    client = client_for("alice@example.com")
    client.post(reverse("analysis:new", args=["discover"]), {"max_lag": "2", "fdr": "10", "days": "0"})
    work()
    with subject_context(alice.subject_id):
        run = AnalysisRun.objects.get()
    assert run.status == "done"
    found = {(f["x"], f["y"], f["lag"]) for f in run.result["findings"]}
    assert ("obs:loinc:40443-4", "obs:kindly:cpap.ahi", 1) in found
    page = analysis_result(client, run.pk)["text"]
    assert "Atmung (CPAP) · Herz und Kreislauf" in page and "Ruhepuls" in page


def test_orders_are_checked(alice):
    client = client_for("alice@example.com")
    synthetic_days(alice, days=5)
    assert client.get(reverse("analysis:new", args=["unknown"])).status_code == 404
    response = client.post(
        reverse("analysis:new", args=["association"]),
        {"x": "obs:loinc:40443-4", "y": "obs:loinc:40443-4", "max_lag": "9"},
    )
    assert response.url == reverse("analysis:new", args=["association"])  # back to the form, the errors as messages

    def order(values):
        return client.post(
            "/api/v1/analysis/recipes/association", {"values": values}, content_type="application/json"
        ).json()

    wrong = order({"x": "obs:loinc:40443-4", "y": "obs:loinc:40443-4", "max_lag": "9"})
    assert wrong["href"] == "" and len(wrong["errors"]) >= 1  # said in the form
    assert order({"x": "obs:loinc:2093-3", "y": "obs:kindly:cpap.ahi"})["errors"]  # no data for it: not offered
    assert client.get("/api/v1/analysis/recipes/unknown").status_code == 404
    with subject_context(alice.subject_id):
        assert AnalysisRun.objects.count() == 0


def test_a_failed_order_keeps_only_the_kind_of_error(alice):
    with subject_context(alice.subject_id):
        run = AnalysisRun.objects.create(subject_id=alice.subject_id, recipe="gone", recipe_version=1, params={})
    work()
    with subject_context(alice.subject_id):
        run.refresh_from_db()
    assert run.status == "failed" and run.error == "LookupError"


def test_people_see_only_their_own_orders(alice, bob):
    with subject_context(alice.subject_id):
        run = AnalysisRun.objects.create(subject_id=alice.subject_id, recipe="discover", recipe_version=1, params={})
    other = client_for("bob@example.com")
    assert other.get(reverse("analysis:run", args=[run.pk])).status_code == 404
    assert other.post(reverse("analysis:delete", args=[run.pk])).status_code == 404
    assert other.get(f"/api/v1/analysis/runs/{run.pk}").status_code == 404
    assert other.delete(f"/api/v1/analysis/runs/{run.pk}").status_code == 404
    with subject_context(bob.subject_id):
        assert AnalysisRun.objects.count() == 0
    client = client_for("alice@example.com")
    assert client.post(reverse("analysis:delete", args=[run.pk])).status_code == 302
    with subject_context(alice.subject_id):
        assert AnalysisRun.objects.count() == 0


def test_only_the_worker_writes_results_and_features(alice):
    with subject_context(alice.subject_id):
        run = AnalysisRun.objects.create(subject_id=alice.subject_id, recipe="discover", recipe_version=1, params={})
        with pytest.raises(ProgrammingError), transaction.atomic(using="data"):
            AnalysisRun.objects.filter(pk=run.pk).update(status="done", result={"forged": True})
        with pytest.raises(ProgrammingError), transaction.atomic(using="data"):
            FeatureValue.objects.create(
                subject_id=alice.subject_id, feature="obs:x", day=date(2026, 1, 1), value=1, version=1
            )


def test_export_contains_the_orders(alice):

    from analysis.models import Board

    with subject_context(alice.subject_id):
        AnalysisRun.objects.create(subject_id=alice.subject_id, recipe="discover", recipe_version=1, params={"days": 0})
        Board.objects.create(
            subject_id=alice.subject_id, name="Schlaf", config={"periods": [{"preset": "30"}], "charts": []}
        )
    client = client_for("alice@example.com")
    client.post(reverse("account_reauthenticate"), {"password": PASSWORD})
    from conftest import exported

    data, _ = exported(client, alice)
    assert [a["recipe"] for a in data["analyses"]] == ["discover"]
    assert [b["name"] for b in data["analysis_boards"]] == ["Schlaf"]


def test_the_analysis_page_shows_the_daily_connections(alice):
    synthetic_days(alice)
    client = client_for("alice@example.com")
    assert client.get("/api/v1/analysis").json()["state"] == "first"  # looking for the first time
    with subject_context(alice.subject_id):
        auto = AnalysisRun.objects.get(recipe="discover")
        assert set(AnalysisRun.objects.values_list("recipe", flat=True)) == {
            "discover",
            "trends",
            "normal_ranges",
            "sleep_regularity",
        }  # every analysis that needs no choice, daily
    assert auto.requested_by == "auto"
    client.get("/api/v1/analysis")
    with subject_context(alice.subject_id):
        assert AnalysisRun.objects.count() == 4  # once a day
    work()

    found = client.get("/api/v1/analysis").json()
    page = analyses_page(client)
    assert found["state"] == "cards" and found["connections"] and "Ruhepuls" in page and 'class=\\"dotplot\\"' in page
    assert "Dein letzter Wert für Ruhepuls" in page
    recipes = {r["key"]: r for r in found["recipes"]}
    assert recipes["sleep_regularity"]["sources"][0]["url"] == "https://doi.org/10.1038/s41598-017-03171-4"
    assert recipes["sleep_regularity"]["daily"] and recipes["sleep_regularity"]["today"].startswith("/analysis/run/")
    assert not recipes["association"]["daily"] and recipes["association"]["start"] == "/analysis/new/association/"
    assert "Auftrag" not in page and "Aufträge" not in page and "eigene Analyse" not in page  # an order is internal
    assert found["runs"] == [] and found["all_found"]["href"].startswith("/analysis/run/")

    with db_role("kindly_owner"), subject_context(alice.subject_id):  # a new version of the method: at once
        AnalysisRun.objects.update(recipe_version=1)
    client.get("/api/v1/analysis")
    with subject_context(alice.subject_id):
        assert (
            AnalysisRun.objects.filter(status="queued").count() == 3
        )  # discovery, trends and normal ranges have newer methods
    work()
    with db_role("kindly_owner"), subject_context(alice.subject_id):  # a day later: a new one, the old one goes
        AnalysisRun.objects.update(created_at=timezone.now() - timedelta(days=1))
    client.get("/api/v1/analysis")
    work()
    client.get("/api/v1/analysis")
    with subject_context(alice.subject_id):
        assert AnalysisRun.objects.filter(status="done").count() == 4


def test_hrv_and_sleep_regularity_orders(alice):
    from datetime import datetime
    from datetime import time as clock
    from zoneinfo import ZoneInfo

    from health.models import Episode, Observation

    rng = np.random.default_rng(11)
    start = timezone.localdate() - timedelta(days=90)
    berlin = ZoneInfo("Europe/Berlin")
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        raw = RawRecord.objects.create(
            subject_id=alice.subject_id,
            source="garmin",
            external_account_id="acc",
            data_type="sleep",
            source_key="s",
            payload={},
            payload_sha256=payload_hash({}),
            occurred_at=timezone.now(),
            first_seen_at=timezone.now(),
            last_seen_at=timezone.now(),
        )
        common = {
            "subject_id": alice.subject_id,
            "raw_record": raw,
            "source": "garmin",
            "mapper": "test@1",
            "provenance": "device",
            "tz": "Europe/Berlin",
        }
        for i in range(90):
            day = start + timedelta(days=i)
            strained = i >= 80  # the last ten days: HRV down, resting heart rate up
            value = round(float(np.exp(np.log(45) - (0.3 if strained else 0) + rng.normal(scale=0.08))), 1)
            Observation.objects.create(
                **common, concept_id="kindly:hrv.night_rmssd", day=day, value=value, original_value=value
            )
            pulse = round(float(52 + (6 if strained else 0) + rng.normal(scale=1.5)))
            Observation.objects.create(**common, concept_id="loinc:40443-4", day=day, value=pulse, original_value=pulse)
            Episode.objects.create(
                **common,
                kind_id="kindly:episode.sleep",
                day=day,
                start=datetime.combine(day - timedelta(days=1), clock(23), berlin),
                end=datetime.combine(day, clock(7), berlin),
            )
    client = client_for("alice@example.com")
    assert client.post(reverse("analysis:new", args=["hrv_baseline"]), {"days": "0", "window": "60"}).status_code == 404
    for key in ("normal_ranges", "sleep_regularity"):
        assert client.post(reverse("analysis:new", args=[key]), {"days": "0", "window": "60"}).status_code == 302
    work()
    with subject_context(alice.subject_id):
        normal = AnalysisRun.objects.get(recipe="normal_ranges", requested_by="person")
        sri = AnalysisRun.objects.get(recipe="sleep_regularity", requested_by="person")
    assert normal.status == "done"
    values = {v["code"]: v for v in normal.result["values"]}
    assert (
        set(values) == {"obs:kindly:hrv.night_rmssd", "obs:loinc:40443-4"}
        and len(values["obs:loinc:40443-4"]["days"]) >= 25
    )
    assert values["obs:kindly:hrv.night_rmssd"]["latest"]["state"] == "below"
    assert values["obs:loinc:40443-4"]["latest"]["state"] == "above"
    assert any(d["unusual"] for d in values["obs:loinc:40443-4"]["days"])
    assert set(normal.result["together"]) == set(values)  # both on their unfavourable side at once
    assert sri.status == "done" and sri.result["sri"] == pytest.approx(100) and sri.result["pairs"] == 89
    result = analysis_result(client, normal.pk)
    assert len(result["charts"]) == 2 and all(c["chart"]["band"] and c["title"] for c in result["charts"])
    assert "callout" in result["before"] and "Kein Befund" not in result["text"] and "keine Diagnose" in result["after"]
    assert "<strong>100</strong>" in analysis_result(client, sri.pk)["before"]


# --- The workspace (ADR-0021) -------------------------------------------------------------------------


def _board_frame(days=200, seed=4):
    """Steps drive the next night's sleep; training on Mondays and Thursdays."""
    rng = np.random.default_rng(seed)
    index = pd.date_range(date(2026, 12, 2) - timedelta(days=days - 1), periods=days, freq="D")
    steps = rng.normal(9000, 2000, size=days)
    sleep = 7 + 0.0003 * (np.roll(steps, 1) - 9000) + rng.normal(0, 0.3, size=days)
    training = np.where(index.day_of_week.isin([0, 3]), 1.0, 0.0)
    return pd.DataFrame(
        {"obs:loinc:41950-7": steps, "obs:loinc:93832-4": sleep, "derived:training_day": training}, index=index
    )


def test_a_board_is_checked_before_it_is_stored():
    from analysis import boards

    available = {"obs:loinc:41950-7", "obs:loinc:93832-4"}
    config = boards.clean(
        {
            "periods": [{"preset": "30"}, {"start": "2026-06-30", "end": "2026-06-01"}, {"preset": "x"}],
            "charts": [
                {
                    "id": "c1",
                    "type": "line",
                    "values": [{"f": "obs:loinc:41950-7", "t": "avg7"}, {"f": "obs:secret", "t": "none"}],
                    "width": 9,
                },
                {
                    "id": "c1",
                    "type": "scatter",
                    "x": {"f": "obs:loinc:41950-7"},
                    "values": [{"f": "obs:loinc:93832-4", "t": "rm -rf"}],
                    "lag": 7,
                },
                {"id": "<script>", "type": "table", "values": []},
            ]
            + [{"type": "line", "values": [{"f": "obs:loinc:41950-7"}]}] * 20,
        },
        available,
    )
    assert config["periods"] == [{"preset": "30"}, {"start": "2026-06-01", "end": "2026-06-30"}]
    first, second = config["charts"][:2]
    assert first["values"] == [{"f": "obs:loinc:41950-7", "t": "avg7"}] and first["width"] == 1
    assert second["id"] != "c1" and second["lag"] == 0 and second["values"][0]["t"] == "none"
    assert len(config["charts"]) <= boards.MAX_CHARTS and len({c["id"] for c in config["charts"]}) == len(
        config["charts"]
    )
    assert boards.clean("nonsense", available) == {"periods": [{"preset": "90"}], "charts": []}


def test_starting_tabs_only_with_values_the_person_has():
    from analysis import boards

    tabs = boards.defaults({"obs:loinc:41950-7", "obs:loinc:93832-4", "obs:kindly:sleep.deep"})
    assert [name for name, _ in tabs] == ["Schlaf und Erholung", "Aktivität und Training"]
    sleep = tabs[0][1]
    assert [c["type"] for c in sleep["charts"]] == ["line", "scatter", "table"]
    assert all(
        v["f"] in {"obs:loinc:41950-7", "obs:loinc:93832-4", "obs:kindly:sleep.deep"}
        for c in sleep["charts"]
        for v in c["values"]
    )
    assert boards.defaults(set()) == []


def test_board_charts_compare_periods():
    from analysis import boards

    features = _features()
    config = boards.clean(
        {
            "periods": [{"preset": "90"}, {"start": "2026-06-01", "end": "2026-06-30"}],
            "charts": [
                {"id": "c1", "type": "line", "values": [{"f": "obs:loinc:41950-7", "t": "avg7"}]},
                {
                    "id": "c2",
                    "type": "scatter",
                    "x": {"f": "obs:loinc:41950-7", "t": "none"},
                    "values": [{"f": "obs:loinc:93832-4", "t": "none"}],
                    "lag": 1,
                },
                {
                    "id": "c3",
                    "type": "table",
                    "values": [{"f": "obs:loinc:41950-7", "t": "none"}],
                    "group": "period",
                    "filter": "training",
                },
                {"id": "c4", "type": "table", "values": [{"f": "obs:loinc:93832-4", "t": "none"}], "group": "month"},
            ],
        },
        set(features),
    )
    result = boards.compute(config, _board_frame(), features, date(2026, 12, 2))
    assert [p["label"] for p in result["periods"]] == ["Letzte 90 Tage", "01.06.2026 – 30.06.2026"]
    assert result["periods"][0]["days"] == 90
    line = result["charts"]["c1"]
    assert [(s["value"], s["period"]) for s in line["series"]] == [(0, 0), (0, 1)]
    assert len(line["series"][0]["points"]) == 90 and line["values"][0]["label"] == "Schritte (7-Tage-Mittel)"
    scatter = result["charts"]["c2"]
    assert scatter["when"] == "in der Nacht darauf"
    trend = scatter["periods"][0]["trend"]
    assert trend["r"] > 0.5 and trend["n"] == 89 and trend["words"] == "deutlich"
    training = result["charts"]["c3"]
    assert training["filter"] == "Trainingstage"
    assert [c["n"] for c in training["rows"][0]["cells"]] == [25] and "delta" in training["rows"][1]["cells"][0]
    months = result["charts"]["c4"]["rows"]
    assert months[0]["label"] == "Dezember 2026" and months[0]["cells"][0]["n"] == 2
    assert months[0]["expected"] == 2 and "delta" in months[0]["cells"][0] and "delta" not in months[-1]["cells"][0]
    assert months[0]["cells"][0]["delta"] == pytest.approx(
        months[0]["cells"][0]["mean"] - months[1]["cells"][0]["mean"], abs=0.01
    )


def test_table_sums_only_for_values_that_add_up():
    from analysis import boards

    features = _features()
    config = boards.clean(
        {
            "periods": [{"preset": "90"}],
            "charts": [
                {
                    "id": "c1",
                    "type": "table",
                    "group": "week",
                    "sums": True,
                    "values": [{"f": "obs:loinc:41950-7", "t": "none"}, {"f": "obs:loinc:93832-4", "t": "none"}],
                },
            ],
        },
        set(features),
    )
    assert config["charts"][0]["sums"] is True
    table = boards.compute(config, _board_frame(), features, date(2026, 12, 2))["charts"]["c1"]
    assert [v["additive"] for v in table["values"]] == [True, False]
    full = next(r for r in table["rows"] if r.get("expected") == 7)
    steps, sleep = full["cells"]
    assert steps["sum"] == pytest.approx(steps["mean"] * 7, rel=0.01) and "sum" not in sleep
    assert table["rows"][0]["expected"] < 7  # the running week: only partly in the period


def test_the_workspace_pages(alice, bob):
    from analysis.models import Board

    synthetic_days(alice)
    client = client_for("alice@example.com")
    client.get("/api/v1/analysis")
    work()  # the features exist from now on
    shown = client.get("/api/v1/analysis").json()["tabs"]
    with subject_context(alice.subject_id):
        tabs = list(Board.objects.all())
    assert [t.name for t in tabs] == ["Schlaf und Erholung", "CPAP"]
    assert [t["name"] for t in shown] == ["Trends", "Erkunden", "Schlaf und Erholung", "CPAP"]
    assert shown[2]["href"] == reverse("analysis:board", args=[tabs[0].pk])

    tab = tabs[0]
    page = client.get(reverse("analysis:board", args=[tab.pk])).content.decode()
    assert 'id="app"' in page and "boardcharts.js" in page  # the app's shell, with the chart library
    shown = client.get(f"/api/v1/analysis/tabs/{tab.pk}").json()
    assert shown["name"] == "Schlaf und Erholung" and shown["config"]["charts"] and shown["options"]["limits"]["charts"]
    assert {"Ruhepuls"} <= {v["name"] for v in shown["options"]["values"]} and shown["options"]["presets"]["90"]
    data = client.get(f"/api/v1/analysis/tabs/{tab.pk}/charts").json()
    assert data["periods"][0]["label"] == "Letzte 90 Tage" and data["charts"]

    config = {
        "periods": [{"preset": "30"}],
        "charts": [
            {
                "id": "c1",
                "type": "scatter",
                "x": {"f": "obs:loinc:40443-4", "t": "none"},
                "values": [{"f": "obs:kindly:cpap.ahi", "t": "none"}],
                "lag": 1,
                "width": 2,
            }
        ],
    }
    answer = client.put(f"/api/v1/analysis/tabs/{tab.pk}", {"config": config}, content_type="application/json").json()
    assert answer["config"]["charts"][0]["width"] == 2
    assert answer["data"]["charts"]["c1"]["periods"][0]["trend"]["n"] >= 20
    assert client.put(f"/api/v1/analysis/tabs/{tab.pk}", "{", content_type="application/json").status_code in (400, 422)
    nonsense = client.put(f"/api/v1/analysis/tabs/{tab.pk}", {"config": "x"}, content_type="application/json").json()
    assert nonsense["config"]["charts"] == [] and nonsense["config"]["periods"]  # checked: an empty tab, never an error
    client.put(f"/api/v1/analysis/tabs/{tab.pk}", {"config": config}, content_type="application/json")

    other = client_for("bob@example.com")
    assert other.get(reverse("analysis:board", args=[tab.pk])).status_code == 404
    for call in (other.get, other.delete):
        assert call(f"/api/v1/analysis/tabs/{tab.pk}").status_code == 404
    assert other.get(f"/api/v1/analysis/tabs/{tab.pk}/charts").status_code == 404
    assert (
        other.put(f"/api/v1/analysis/tabs/{tab.pk}", {"config": {}}, content_type="application/json").status_code == 404
    )
    assert (
        other.patch(f"/api/v1/analysis/tabs/{tab.pk}", {"name": "Meins"}, content_type="application/json").status_code
        == 404
    )

    response = client.post(
        reverse("analysis:board_add_finding"), {"x": "obs:loinc:40443-4", "y": "obs:kindly:cpap.ahi", "lag": "1"}
    )
    with subject_context(alice.subject_id):
        added = next(b for b in Board.objects.all() if b.name == "Zusammenhänge")  # the name is sealed (ADR-0116)
    assert response.url == reverse("analysis:board", args=[added.pk])
    assert added.config["charts"][0]["type"] == "scatter" and added.config["charts"][0]["lag"] == 1
    assert (
        client.post(reverse("analysis:board_add_finding"), {"x": "obs:x", "y": "obs:kindly:cpap.ahi"}).status_code
        == 404
    )
    again = client.post(
        "/api/v1/analysis/tabs/finding",
        {"x": "obs:kindly:cpap.ahi", "y": "obs:loinc:40443-4"},
        content_type="application/json",
    )
    assert again.json()["href"] == reverse("analysis:board", args=[added.pk])  # the same tab, a second chart
    wrong = client.post("/api/v1/analysis/tabs/finding", {"x": "obs:x", "y": "obs:y"}, content_type="application/json")
    assert wrong.status_code == 404
    made = client.post("/api/v1/analysis/tabs").json()["href"]
    client.post(reverse("analysis:board_delete", args=[int(made.rstrip("/").rsplit("/", 1)[1])]))

    client.post(reverse("analysis:board_rename", args=[added.pk]), {"name": "Meine Paare"})
    renamed = client.patch(f"/api/v1/analysis/tabs/{added.pk}", {"name": " Paare "}, content_type="application/json")
    assert renamed.json()["saved"] and client.get(f"/api/v1/analysis/tabs/{added.pk}").json()["name"] == "Paare"
    assert (
        client.patch(f"/api/v1/analysis/tabs/{added.pk}", {"name": " "}, content_type="application/json").status_code
        == 400
    )
    client.post(reverse("analysis:board_rename", args=[added.pk]), {"name": "Meine Paare"})
    new = client.post(reverse("analysis:board_new"))
    assert client.delete(f"/api/v1/analysis/tabs/{tab.pk}").json()["said"][0]["text"] == "Der Tab ist gelöscht."
    with subject_context(alice.subject_id):
        assert sorted(b.name for b in Board.objects.all()) == ["CPAP", "Meine Paare", "Neuer Tab"]
    assert new.status_code == 302


def test_a_rolling_average_of_any_length():
    from analysis import boards

    config = boards.clean(
        {
            "periods": [{"preset": "14"}],
            "charts": [
                {
                    "id": "c1",
                    "type": "line",
                    "values": [
                        {"f": "obs:loinc:41950-7", "t": "avg", "w": 21},
                        {"f": "obs:loinc:93832-4", "t": "avg", "w": 99},
                    ],
                }
            ],
        },
        {"obs:loinc:41950-7", "obs:loinc:93832-4"},
    )
    assert [v["w"] for v in config["charts"][0]["values"]] == [21, 7]  # out of range: the default
    result = boards.compute(config, _board_frame(), _features(), date(2026, 12, 2))
    line = result["charts"]["c1"]
    assert result["periods"][0]["days"] == 14 and len(line["series"][0]["points"]) == 14
    assert line["values"][0]["label"] == "Schritte (Mittel über 21 Tage)"
    frame = _board_frame()
    expected = frame["obs:loinc:41950-7"].iloc[-21:].mean()
    assert line["series"][0]["points"][-1][1] == pytest.approx(expected, abs=0.01)


def test_exploring_stores_nothing_until_saved(alice):
    from analysis.models import Board

    synthetic_days(alice)
    client = client_for("alice@example.com")
    client.get("/api/v1/analysis")
    work()
    assert b'id="app"' in client.get(reverse("analysis:explore")).content
    page = client.get("/api/v1/analysis/explore").json()
    assert (
        page["max_window"] == 28
        and page["first_day"]
        and page["options"]["values"]
        and page["tabs"][1]["key"] == "explore"
    )
    with subject_context(alice.subject_id):
        before = Board.objects.count()
    config = {
        "periods": [{"preset": "30"}, {"start": "2025-11-01", "end": "2025-11-30"}],
        "charts": [
            {
                "id": "c1",
                "type": "scatter",
                "x": {"f": "obs:loinc:40443-4", "t": "avg", "w": 3},
                "values": [{"f": "obs:kindly:cpap.ahi", "t": "none"}],
                "lag": 1,
            }
        ],
    }
    answer = client.post("/api/v1/analysis/charts", {"config": config}, content_type="application/json").json()
    assert answer["data"]["charts"]["c1"]["periods"][0]["trend"]["n"] >= 20
    assert answer["data"]["periods"][1]["label"] == "01.11.2025 – 30.11.2025"
    with subject_context(alice.subject_id):
        assert Board.objects.count() == before
    saved = client.post(
        "/api/v1/analysis/explore/tab", {"config": config, "name": "Puls und AHI"}, content_type="application/json"
    ).json()
    with subject_context(alice.subject_id):
        board = next(b for b in Board.objects.all() if b.name == "Puls und AHI")
    assert saved["href"] == reverse("analysis:board", args=[board.pk]) and board.config["charts"][0]["x"]["w"] == 3
    assert client.post("/api/v1/analysis/charts", "[", content_type="application/json").status_code in (400, 422)
    for _n in range(12):  # at most twelve tabs: said, not an error
        full = client.post("/api/v1/analysis/explore/tab", {"config": config}, content_type="application/json").json()
    assert full == {"href": "", "error": "Höchstens 12 Tabs."}


def _weekly_series(days=210, seed=9):
    """Higher on weekends, a step up after day 120, a little noise."""
    rng = np.random.default_rng(seed)
    index = pd.date_range("2026-01-05", periods=days, freq="D")  # a Monday
    weekend = np.where(index.day_of_week >= 5, 2.0, 0.0)
    step = np.where(np.arange(days) >= 120, 3.0, 0.0)
    return pd.Series(10 + weekend + step + rng.normal(0, 0.5, size=days), index=index)


def test_patterns_of_one_value():
    series = _weekly_series()
    weekdays = methods.weekday_profile(series)
    assert weekdays["p"] < 0.01 and weekdays["days"][5]["mean"] > weekdays["days"][2]["mean"] + 1
    acf = methods.autocorrelation(series - series.rolling(28, center=True, min_periods=1).mean())
    assert 7 in acf["peaks"]
    changes = methods.change_points(series)
    assert len(changes) == 1 and changes[0]["day"] == "2026-05-05" and changes[0]["after"] - changes[0]["before"] > 2.5
    trend = methods.trend(series)
    assert trend["low"] > 0 and len(trend["level"]) > 150
    assert methods.month_profile(series) is None  # less than a year
    flat = pd.Series(np.random.default_rng(1).normal(5, 1, size=200), index=pd.date_range("2026-01-01", periods=200))
    assert methods.change_points(flat) == [] and methods.weekday_profile(flat)["p"] > 0.01


def test_board_patterns_and_weekly_resolution():
    from analysis import boards

    frame = _board_frame()
    features = _features()
    available = set(frame.columns)
    config = boards.clean(
        {
            "periods": [{"preset": "180"}],
            "charts": [
                {
                    "id": "c1",
                    "type": "pattern",
                    "values": [{"f": "obs:loinc:41950-7", "t": "none"}, {"f": "obs:loinc:93832-4"}],
                },
                {"id": "c2", "type": "line", "values": [{"f": "obs:loinc:41950-7", "t": "none"}], "res": "week"},
                {"id": "c3", "type": "line", "values": [{"f": "obs:loinc:41950-7", "t": "none"}], "res": "month"},
            ],
        },
        available,
    )
    assert len(config["charts"][0]["values"]) == 1 and config["charts"][1]["res"] == "week"
    result = boards.compute(config, frame, features, date(2026, 12, 2))
    pattern = result["charts"]["c1"]
    assert len(pattern["daily"]) == 180 and len(pattern["weekdays"]["days"]) == 7 and pattern["trend"]["words"]
    assert pattern["acf"]["values"][0]["lag"] == 1
    weeks = result["charts"]["c2"]["series"][0]["points"]
    assert 26 <= len(weeks) <= 27 and all(date.fromisoformat(p[0]).weekday() == 0 for p in weeks)
    months = result["charts"]["c3"]["series"][0]["points"]
    assert [p[0][-2:] for p in months] == ["01"] * len(months) and len(months) == 7


def test_striking_patterns_for_the_discovery_page():
    from analysis.present import pattern_cards

    index = pd.date_range("2026-01-05", periods=210, freq="D")
    rng = np.random.default_rng(4)
    frame = pd.DataFrame(
        {
            "obs:loinc:93832-4": 7
            + np.where(index.day_of_week >= 5, 1.0, 0.0)
            + rng.normal(0, 0.3, 210),  # weekend sleep
            "obs:loinc:40443-4": 58
            - np.where(np.arange(210) >= 100, 4.0, 0.0)
            + rng.normal(0, 1, 210),  # lower since day 100
            "obs:loinc:41950-7": rng.normal(9000, 2000, 210),  # nothing
        },
        index=index,
    )
    found = methods.notable_patterns(frame, list(frame.columns))
    kinds = {f["code"]: f["kind"] for f in found}
    assert kinds == {"obs:loinc:93832-4": "weekday", "obs:loinc:40443-4": "change"}
    cards = pattern_cards(found, _features())
    texts = {c["name"]: c["text"] for c in cards}
    assert texts["Schlafdauer"].startswith("am Wochenende länger: 8 h")
    assert texts["Ruhepuls"].startswith("seit 15.04.2026 niedriger: im Schnitt")
    assert all("," not in c.get("cut", "") for c in cards)


# --- Trends, layers and further chart kinds (ADR-0025) --------------------------------------------------


def _ar1(n, phi, rng):
    noise = rng.normal(size=n)
    values = np.zeros(n)
    for i in range(1, n):
        values[i] = phi * values[i - 1] + noise[i]
    return values


def test_trend_test_finds_a_trend_and_keeps_false_alarms_low():
    rng = np.random.default_rng(3)
    index = pd.date_range("2026-01-01", periods=200, freq="D")
    rising = pd.Series(_ar1(200, 0.5, rng) + np.arange(200) * 0.02, index=index)
    result = methods.trend_test(rising)
    assert result["p"] < 0.001 and methods.trend_words(result) == "rising" and not result["weekly"]
    assert result["low"] < 0.6 < result["high"]  # the true slope: 0.02 a day, 0.6 per 30 days
    assert result["start"] == "2026-01-01" and result["end"] == "2026-07-19"
    # autocorrelated noise without a trend: neighbouring days resemble each other, the test must not be fooled
    alarms = sum(methods.trend_test(pd.Series(_ar1(150, 0.7, rng), index=index[:150]))["p"] < 0.05 for _ in range(100))
    assert alarms <= 12
    # long series: weekly means
    long = pd.Series(_ar1(700, 0.5, rng) - np.arange(700) * 0.01, index=pd.date_range("2024-01-01", periods=700))
    weekly = methods.trend_test(long)
    assert weekly["weekly"] and weekly["n"] == 100 and methods.trend_words(weekly) == "falling"
    assert methods.trend_test(pd.Series([1.0] * 50, index=index[:50])) is None
    assert methods.trend_test(rising[:5]) is None


def test_box_stats_and_histogram_edges():
    stats = methods.box_stats([1, 2, 3, 4, 5, 6, 7, 8, 9, 100, None, float("nan")])
    assert stats["n"] == 10 and stats["median"] == 5.5 and stats["high"] == 9 and stats["max"] == 100
    assert methods.box_stats([]) is None
    edges = methods.histogram_edges(list(np.random.default_rng(1).normal(size=300)))
    assert methods.MIN_BINS + 1 <= len(edges) <= methods.MAX_BINS + 1 and edges == sorted(edges)
    assert methods.histogram_edges([2.0, 2.0]) == []


def test_line_chart_layers_and_new_chart_kinds():
    from analysis import boards

    frame = _board_frame(days=200)
    frame["obs:loinc:93832-4"] += np.arange(200) * 0.01  # sleep rises
    features = _features()
    available = set(frame.columns)
    config = boards.clean(
        {
            "periods": [{"preset": "180"}, {"preset": "30"}],
            "charts": [
                {
                    "id": "c1",
                    "type": "line",
                    "values": [{"f": "obs:loinc:93832-4", "t": "none"}],
                    "ma": [7, 28, 90, 5, True],
                    "trend": True,
                    "curve": True,
                },
                {"id": "c2", "type": "box", "values": [{"f": "obs:loinc:41950-7", "t": "none"}], "group": "weekday"},
                {"id": "c3", "type": "hist", "values": [{"f": "obs:loinc:93832-4", "t": "none"}]},
                {
                    "id": "c4",
                    "type": "calendar",
                    "values": [{"f": "obs:loinc:93832-4", "t": "none"}, {"f": "obs:loinc:41950-7"}],
                },
                {"id": "c5", "type": "box", "values": [{"f": "obs:loinc:41950-7", "t": "none"}], "group": "month"},
                {"id": "c6", "type": "table", "values": [{"f": "obs:loinc:41950-7", "t": "none"}], "group": "weekday"},
            ],
        },
        available,
    )
    line = config["charts"][0]
    assert line["ma"] == [7, 28] and line["trend"] is True and line["curve"] is True
    assert len(config["charts"][3]["values"]) == 1
    result = boards.compute(config, frame, features, date(2026, 12, 2))
    first = result["charts"]["c1"]["series"][0]
    assert [m["w"] for m in first["ma"]] == [7, 28] and len(first["ma"][0]["points"]) == 180
    assert first["trend"]["direction"] == "rising" and first["trend"]["words"] == "steigend"
    assert len(first["curve"]) == 180
    box = result["charts"]["c2"]
    assert len(box["categories"]) == 7 and len(box["boxes"]) == 14  # 7 weekdays, two periods
    assert {b["period"] for b in box["boxes"]} == {0, 1}
    assert all(b["q1"] <= b["median"] <= b["q3"] and b["low"] <= b["q1"] for b in box["boxes"])
    hist = result["charts"]["c3"]["panels"][0]
    assert sum(hist["periods"][0]["counts"]) == 180 and sum(hist["periods"][1]["counts"]) == 30
    calendar = result["charts"]["c4"]
    assert len(calendar["periods"][0]["days"]) == 180 and len(calendar["breaks"]) == boards.CALENDAR_STEPS + 1
    months = result["charts"]["c5"]["categories"]
    assert len(months) >= 7 and len(result["charts"]["c6"]["rows"]) == 14
    # a filter leaves days out of the boxes but the averages run on
    filtered = boards.compute(
        boards.clean(
            {
                "periods": [{"preset": "90"}],
                "charts": [
                    {
                        "id": "c1",
                        "type": "line",
                        "values": [{"f": "obs:loinc:41950-7", "t": "none"}],
                        "ma": [7],
                        "filter": "training",
                    },
                    {
                        "id": "c2",
                        "type": "box",
                        "values": [{"f": "obs:loinc:41950-7", "t": "none"}],
                        "filter": "weekend",
                    },
                ],
            },
            available,
        ),
        frame,
        features,
        date(2026, 12, 2),
    )
    assert len(filtered["charts"]["c1"]["series"][0]["ma"][0]["points"]) > len(
        filtered["charts"]["c1"]["series"][0]["points"]
    )
    assert filtered["charts"]["c2"]["boxes"][0]["n"] in (25, 26, 27)


def _trend_days(alice, days=120):
    from health.models import Observation

    rng = np.random.default_rng(5)
    start = timezone.localdate() - timedelta(days=days - 1)
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        raw = RawRecord.objects.create(
            subject_id=alice.subject_id,
            source="garmin",
            external_account_id="acc",
            data_type="daily",
            source_key="d",
            payload={},
            payload_sha256=payload_hash({}),
            occurred_at=timezone.now(),
            first_seen_at=timezone.now(),
            last_seen_at=timezone.now(),
        )
        common = {
            "subject_id": alice.subject_id,
            "raw_record": raw,
            "source": "garmin",
            "mapper": "test@1",
            "provenance": "device",
            "tz": "Europe/Berlin",
        }
        for i in range(days):
            day = start + timedelta(days=i)
            for concept, value in (
                ("kindly:hrv.night_rmssd", 40 + i * 0.1 + rng.normal(0, 2)),
                ("loinc:40443-4", 55 + rng.normal(0, 2)),
            ):
                value = round(float(value), 1)
                Observation.objects.create(**common, concept_id=concept, day=day, value=value, original_value=value)


def test_trend_analysis_daily_and_started_by_the_person(alice):
    _trend_days(alice)
    client = client_for("alice@example.com")
    assert b'id="app"' in client.get(reverse("analysis:trends")).content
    assert client.get("/api/v1/analysis/trends").json()["state"] == "first"  # looking for the first time
    work()
    with subject_context(alice.subject_id):
        run = AnalysisRun.objects.get(recipe="trends", requested_by="auto")
    assert run.status == "done" and run.result["windows"] == [30, 90, 365, 0]
    hrv = next(i for i in run.result["striking"] if i["code"] == "obs:kindly:hrv.night_rmssd")
    assert hrv["direction"] == "rising" and hrv["window"] == 90 and hrv["slope"] == pytest.approx(3, abs=1)
    assert "obs:loinc:40443-4" in run.result["flat"] and run.result["rising"] >= 1
    page = client.get("/api/v1/analysis/trends").json()
    card = next(c for c in page["cards"] if c["code"] == "obs:kindly:hrv.night_rmssd")
    assert (
        card["days"] == 90 and card["text"].startswith("In den letzten 90 Tagen höher geworden") and not card["watched"]
    )
    assert "Ruhepuls" in page["flat"]["names"] and page["state"] == "cards"  # without a clear trend, by name
    assert [s["value"] for s in page["sizes"]] == [0.2, 0.5, 0.8] and "Voreinstellung" in page["sizes"][1]["label"]
    drawn = client.post(
        "/api/v1/analysis/charts",
        {
            "config": {
                "periods": [{"preset": "90"}],
                "charts": [
                    {"id": "c1", "type": "line", "values": [{"f": card["code"], "t": "none"}], "ma": [7], "trend": True}
                ],
            }
        },
        content_type="application/json",
    ).json()
    assert drawn["data"]["charts"]["c1"]["series"][0]["trend"]["words"]  # what the card's sentence is built from
    shown = client.get("/api/v1/analysis").json()["trends"]
    assert shown and "?trend=obs%3Akindly%3Ahrv.night_rmssd&amp;days=90" in shown[0]

    # optional: the person starts one over a period of their own
    assert client.post(reverse("analysis:new", args=["trends"]), {"days": "60", "fdr": "5"}).status_code == 302
    work()
    with subject_context(alice.subject_id):
        own = AnalysisRun.objects.get(recipe="trends", requested_by="person")
    assert own.result["windows"] == [60]
    assert "Rezept-Version" in analysis_result(client, own.pk)["about"]
    assert client.delete(f"/api/v1/analysis/runs/{own.pk}").json()["said"][0]["text"] == "Die Analyse ist gelöscht."
    assert client.get(f"/api/v1/analysis/runs/{own.pk}").status_code == 404


def test_watched_trends(alice):
    import json

    from analysis.models import TrendList

    _trend_days(alice)
    client = client_for("alice@example.com")
    client.get("/api/v1/analysis/trends")
    work()  # the values to choose from come with the first analysis
    url = "/api/v1/analysis/trends"
    answer = client.put(
        url,
        json.dumps(
            {
                "items": [
                    {"code": "obs:loinc:40443-4", "days": 30},
                    {"code": "obs:loinc:40443-4", "days": 90},
                    {"code": "obs:secret", "days": 30},
                    {"code": "obs:kindly:hrv.night_rmssd", "days": 7},
                ]
            }
        ),
        content_type="application/json",
    ).json()
    answer["items"] = [{"code": i["code"], "days": i["days"]} for i in answer["items"]]
    assert answer["items"] == [
        {"code": "obs:loinc:40443-4", "days": 30},
        {"code": "obs:kindly:hrv.night_rmssd", "days": 90},
    ]
    with subject_context(alice.subject_id):
        assert TrendList.objects.get().items == answer["items"]
    page = client.get("/api/v1/analysis/trends").json()
    assert page["mine"][0] == {"code": "obs:loinc:40443-4", "days": 30, "name": "Ruhepuls"} and page["can_add"]
    assert [v["name"] for area in page["options"] for v in area["values"]]  # what can be watched, by area
    assert client.put(url, "nonsense", content_type="application/json").status_code in (400, 422)
    assert client.put(url, {"items": ["x"]}, content_type="application/json").status_code == 422
    from analysis.views import watched_trend_cards

    with subject_context(alice.subject_id):
        cards = watched_trend_cards(alice.subject_id, feature_catalogue_for_test())
    assert [c["code"] for c in cards] == ["obs:loinc:40443-4", "obs:kindly:hrv.night_rmssd"]
    assert cards[1]["direction"] == "rising" and cards[0]["window"] == 30


def feature_catalogue_for_test():
    from analysis.data import feature_catalogue

    return feature_catalogue()


def test_striking_threshold_is_the_persons_choice(alice):
    from analysis import present
    from analysis.models import TrendList

    client = client_for("alice@example.com")
    url = reverse("analysis:trends_size")
    assert client.post(url, {"size": "0.3"}).status_code == 400
    assert client.post(url, {"size": "x"}).status_code == 400
    assert client.post(url, {"size": "0.8"}).status_code == 302
    with subject_context(alice.subject_id):
        assert TrendList.objects.get().striking_size == 0.8
    assert client.get("/api/v1/analysis/trends").json()["size"] == 0.8
    assert client.put("/api/v1/analysis/trends/size", {"size": 0.3}, content_type="application/json").status_code == 400
    assert client.put("/api/v1/analysis/trends/size", {"size": 0.2}, content_type="application/json").json()["saved"]
    with subject_context(alice.subject_id):
        assert TrendList.objects.get().striking_size == 0.2
    result = {
        "striking": [
            {"code": "obs:a", "size": 0.6, "direction": "rising"},
            {"code": "obs:b", "size": 0.25, "direction": "falling"},
        ],
        "flat": [],
    }
    real = present.trend_card
    present.trend_card = lambda item, features: dict(item)
    try:
        assert [c["code"] for c in present.trend_cards(result, {}, 0.2)["cards"]] == ["obs:a", "obs:b"]
        assert [c["code"] for c in present.trend_cards(result, {}, 0.5)["cards"]] == ["obs:a"]
        assert present.trend_cards(result, {}, 0.8)["cards"] == []
    finally:
        present.trend_card = real


def test_daily_analyses_at_night_and_after_new_data(alice):
    """ADR-0027: the worker starts the daily analyses at the night hour and
    soon after new data, not more often than every three hours; it finds
    due persons without seeing their data."""
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from analysis import schedule
    from analysis.models import AnalysisSchedule
    from sources.models import Schedule

    berlin = ZoneInfo("Europe/Berlin")
    assert schedule.next_night(datetime(2026, 12, 3, 4, 0, tzinfo=berlin), 5) == datetime(
        2026, 12, 3, 5, 0, tzinfo=berlin
    )
    assert schedule.next_night(datetime(2026, 12, 3, 5, 0, tzinfo=berlin), 5) == datetime(
        2026, 12, 4, 5, 0, tzinfo=berlin
    )
    Schedule.objects.create(pk=1, analysis_hour=3)
    assert schedule.analysis_hour() == 3

    _trend_days(alice)
    with db_role("kindly_worker"), subject_context(alice.subject_id):
        schedule.data_changed(alice.subject_id)  # as the mapping does after an import
        entry = AnalysisSchedule.objects.get()
    assert entry.due_at > timezone.now() and entry.last_run_at is None
    with db_role("kindly_worker"):
        assert schedule.process_due() == 0  # not yet due
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        AnalysisSchedule.objects.update(due_at=timezone.now() - timedelta(minutes=1))
    with db_role("kindly_worker"):
        assert schedule.process_due() == 1
        assert schedule.process_due() == 0
    with subject_context(alice.subject_id):
        entry = AnalysisSchedule.objects.get()
        runs = AnalysisRun.objects.filter(requested_by="auto")
        assert sorted(runs.values_list("recipe", flat=True)) == sorted(schedule.DAILY)
    assert entry.due_at == schedule.next_night(entry.last_run_at)
    assert work() == 4

    # new data three hours after the last run at the earliest
    with db_role("kindly_worker"), subject_context(alice.subject_id):
        schedule.data_changed(alice.subject_id)
        due = AnalysisSchedule.objects.get().due_at
    # (the nightly run may come earlier: shortly before the night hour it stays)
    assert due >= min(entry.last_run_at + schedule.MIN_GAP, schedule.next_night(entry.last_run_at)) - timedelta(
        seconds=1
    )

    # a second round replaces the daily results of the first
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        AnalysisSchedule.objects.update(due_at=timezone.now() - timedelta(minutes=1))
    with db_role("kindly_worker"):
        schedule.process_due()
    work()
    with subject_context(alice.subject_id):
        assert AnalysisRun.objects.filter(requested_by="auto").count() == 4
    # the page does not start them again on the same day
    client_for("alice@example.com").get("/api/v1/analysis")
    with subject_context(alice.subject_id):
        assert not AnalysisRun.objects.filter(requested_by="auto", status="queued").exists()


def test_worker_sees_only_the_times_of_others(alice, bob):
    from analysis.models import AnalysisSchedule

    with db_role("kindly_owner"):
        for person in (alice, bob):
            ensure_subject(person.subject_id)
            with subject_context(person.subject_id):
                AnalysisSchedule.objects.create(subject_id=person.subject_id, due_at=timezone.now())
    with db_role("kindly_web"), subject_context(alice.subject_id):
        assert AnalysisSchedule.objects.count() == 1
    with db_role("kindly_worker"):
        assert AnalysisSchedule.objects.count() == 2


def test_named_periods(alice, bob):
    """ADR-0028: the person names a window; kindly adds before/with CPAP."""
    import json

    from analysis import boards
    from analysis.data import named_periods

    with db_role("kindly_owner"):
        ensure_subject(alice.subject_id)
        with subject_context(alice.subject_id):
            first = timezone.localdate() - timedelta(days=99)
            for i in range(100):
                day = first + timedelta(days=i)
                FeatureValue.objects.create(
                    subject_id=alice.subject_id, feature="obs:loinc:40443-4", day=day, value=55, version=1
                )
                if i >= 60:
                    FeatureValue.objects.create(
                        subject_id=alice.subject_id, feature="obs:kindly:cpap.ahi", day=day, value=3, version=1
                    )
    client = client_for("alice@example.com")
    url = "/api/v1/analysis/periods"
    answer = client.post(
        url,
        json.dumps({"name": " Urlaub ", "start": "2026-08-20", "end": "2026-08-01"}),
        content_type="application/json",
    ).json()
    assert answer["error"] == ""
    own = [n for n in answer["named"] if n["own"]]
    assert own == [
        {
            "key": f"p{own[0]['id']}",
            "id": own[0]["id"],
            "name": "Urlaub",
            "start": "2026-08-01",
            "end": "2026-08-20",
            "own": True,
        }
    ]
    assert [n for n in answer["named"] if not n["own"]] == []  # no CPAP periods of kindly's (request, 2026-12-17
    wrong = client.post(url, json.dumps({"name": "", "start": "x", "end": "y"}), content_type="application/json")
    assert wrong.status_code == 400
    # nobody else sees or deletes it
    other = client_for("bob@example.com")
    other.delete(f"{url}/{own[0]['id']}")
    with subject_context(alice.subject_id):
        assert len([n for n in named_periods(alice.subject_id) if n["own"]]) == 1
    assert not [n for n in client.delete(f"{url}/{own[0]['id']}").json()["named"] if n["own"]]
    with subject_context(alice.subject_id):
        assert not [n for n in named_periods(alice.subject_id) if n["own"]]
    # on a tab the period keeps its name as the label
    config = boards.clean(
        {"periods": [{"start": "2026-08-01", "end": "2026-08-20", "name": "Urlaub"}], "charts": []}, set()
    )
    assert config["periods"] == [{"start": "2026-08-01", "end": "2026-08-20", "name": "Urlaub"}]
    from datetime import date as day_type

    assert boards.period_label(config["periods"][0], day_type(2026, 8, 1), day_type(2026, 8, 20)) == "Urlaub"
    assert "cpap_with" not in [n["key"] for n in client.get("/api/v1/analysis/explore").json()["named"]]


def test_suggestions_follow_the_own_data_and_name_their_sources(make_user, monkeypatch):
    """ADR-0034: shown only when the data meets the condition; every one with a
    source (a DOI link) and its kind of evidence."""
    from analysis import advice

    for a in advice.ALL:
        assert a.sources and all(url.startswith("https://doi.org/") for _c, url in a.sources)
        assert str(a.evidence) and str(a.condition) and str(a.more)

    import pandas as pd
    from django.utils import timezone as tz

    today = pd.Timestamp(tz.localdate())
    days = pd.date_range(today - pd.Timedelta(days=6), today, freq="D")
    frame = pd.DataFrame(
        {advice.SLEEP: [6.2] * 7, advice.STEPS: [9000] * 7, advice.MODERATE: [10] * 7, advice.VIGOROUS: [0] * 7},
        index=days,
    )
    monkeypatch.setattr("analysis.data.matrix", lambda codes, since=None: frame)
    status = {
        "sleep": {"sri": 90, "months_raw": [{"month": "2026-11", "sri": 70}]},
        "normal": {"items": [{"code": "obs:loinc:40443-4", "attention": True}]},
    }
    keys = [a.key for a in advice.for_person(status)]
    # one value alone outside its range is no reason to recover (AN-08)
    assert keys == ["sleep_duration", "activity", "sleep_regularity"]  # not the steps: 9,000 a day
    status["normal"]["together"] = "Ruhepuls and HRV are outside …"
    assert [a.key for a in advice.for_person(status)][-1] == "recovery"
    old = frame.set_axis(days - pd.Timedelta(days=30))  # nothing in the last 7 days: no suggestion from it
    monkeypatch.setattr("analysis.data.matrix", lambda codes, since=None: old)
    assert advice.for_person({}) == []


def test_obvious_connections_are_folded_away():
    """request, 2026-12-05: a training day and drinking more is trivial."""
    from analysis.features import obvious
    from analysis.present import discovery

    f = _features()
    assert obvious(f["derived:training_day"], f["obs:kindly:hydration.intake"], 0)
    assert obvious(f["obs:kindly:hydration.intake"], f["derived:training_day"], 0)
    assert obvious(f["obs:loinc:41950-7"], f["obs:kindly:nutrition.energy"], 1)
    assert (
        obvious(f["obs:kindly:nutrition.energy"], f["obs:loinc:41950-7"], 1) is None
    )  # eating, then moving: not obvious
    assert obvious(f["obs:kindly:nutrition.salt"], f["obs:loinc:29463-7"], 1)
    assert obvious(f["obs:kindly:nutrition.alcohol"], f["obs:kindly:hrv.night_rmssd"], 1) is None  # differs per person
    item = {
        "x": "derived:training_day",
        "y": "obs:kindly:hydration.intake",
        "lag": 0,
        "effect": 0.6,
        "low": 0.5,
        "high": 0.7,
        "p": 0.001,
        "n": 100,
        "q": 0.01,
        "stable": True,
    }
    page = discovery({"significant": 1, "findings": [item]}, f)
    assert page["groups"] == [] and len(page["obvious"]) == 1 and "trinkt" in page["obvious"][0]["why"]


def test_a_finished_discovery_is_presented_once_per_language():
    """ADR-0100: the page of a finished run is kept in the process, by run and language."""
    from types import SimpleNamespace

    from django.utils import timezone, translation

    from analysis import present

    calls = []
    original = present.discovery

    def counting(result, features):
        calls.append(1)
        return original(result, features)

    run = SimpleNamespace(pk=-1, recipe_version=1, finished_at=timezone.now(), result={"findings": []})
    present.discovery = counting
    try:
        with translation.override("de"):
            first = present.discovery_of(run, {})
            assert present.discovery_of(run, {}) is first
        with translation.override("en"):
            present.discovery_of(run, {})
    finally:
        present.discovery = original
    assert len(calls) == 2


def test_weather_is_only_a_trigger_and_a_stressful_day_no_finding():
    """request, 2026-12-08: the weather is no value of the person (no trend, no outcome), and "a stressful day, a
    stressful night" is no finding."""
    from analysis.features import Feature, constructed, outside
    from analysis.present import finding

    def f(code, family):
        return Feature(code, code, "1", family, (), 1, 0)

    sunset, steps = f("obs:kindly:weather.sunset", "environment"), f("obs:loinc:41950-7", "activity")
    assert outside(sunset) and not outside(steps)
    # the calendar is context like the weather (request, 2026-12-14: no pattern of its own, never an outcome
    busy = f("obs:kindly:calendar.evening", "stress")
    assert outside(busy)
    late = {"x": steps.code, "y": busy.code, "lag": 1, "effect": 0.4, "level": 3, "stable": True, "n": 90}
    assert finding(late, {busy.code: busy, steps.code: steps}) is None
    stress, night = f("obs:kindly:stress.avg", "stress_garmin"), f("obs:kindly:sleep.stress", "stress_garmin")
    assert constructed(stress, night, 0) and constructed(stress, f("obs:kindly:sleep.hr_avg", "vitals"), 1)
    features = {sunset.code: sunset, steps.code: steps}
    item = {"x": steps.code, "y": sunset.code, "lag": 1, "effect": 0.4, "level": 3, "stable": True, "n": 90}
    assert finding(item, features) is None  # the weather the day after: never an outcome


def test_line_charts_carry_statistical_values():
    """request, 2026-12-08: statistical values on request: per value and per pair, on day values."""
    from datetime import date

    import numpy as np
    import pandas as pd

    from analysis import boards
    from analysis.features import Feature

    days = pd.date_range("2026-06-01", periods=120, freq="D")
    rng = np.random.default_rng(1)
    a = rng.normal(60, 5, len(days))
    frame = pd.DataFrame({"obs:a": a, "obs:b": a * 0.5 + rng.normal(0, 2, len(days))}, index=days)
    features = {c: Feature(c, c, "1", "f" + c[-1], (), 1, 0) for c in frame.columns}
    config = boards.clean(
        {
            "periods": [{"kind": "last", "days": 120}],
            "charts": [{"type": "line", "values": [{"f": "obs:a", "t": "none"}, {"f": "obs:b", "t": "none"}]}],
        },
        set(frame.columns),
    )
    chart = next(iter(boards.compute(config, frame, features, date(2026, 9, 28))["charts"].values()))
    stats = chart["stats"][0]
    assert stats["values"][0]["n"] >= 80 and abs(stats["values"][0]["mean"] - 60) < 2
    same_day = stats["pairs"][0]
    assert same_day["lag"] == 0 and same_day["r"] > 0.6 and same_day["effect"] > 0.5 and same_day["p"] < 0.001
    assert len(stats["pairs"]) == 3  # same day and one day apart in both directions


def test_durations_read_as_hours_and_minutes():
    """request, 2026-12-08: "sleep need 450 min" is no time: durations in hours and minutes everywhere."""
    from django.utils import translation

    from health.units import amount, minutes_text, shown_unit

    with translation.override("de"):
        assert amount(450, "min", 0) == "7 h 30 min"
        assert amount(45, "min", 0) == "45 min"
        assert amount(7.5, "h", 2) == "7 h 30 min"
        assert amount(420, "min", 0) == "7 h"
        assert amount(-3.9, "min", 0, sign=True) == "−4 min"
        assert amount(-3.9, "min", 1, sign=True) == "−3,9 min"
        assert amount(-48, "min", 0, sign=True) == "−48 min"
        assert amount(72, "min", 0, sign=True) == "+1 h 12 min"
        assert amount(7.25, "h", 2, code="kindly:weather.sunrise") == "7:15"  # a time of day, not a duration
        assert amount(62.5, "kg", 1) == "62,5 kg"
        assert minutes_text(30) == "30 min"
    assert shown_unit("min") == "" and shown_unit("h") == "" and shown_unit("kg") == "kg"


def test_chart_meta_marks_durations():
    from analysis import boards
    from analysis.features import Feature

    features = {
        "obs:kindly:sleep.need": Feature("obs:kindly:sleep.need", "Sleep need", "min", "sleep", (), 1, 0),
        "obs:kindly:x": Feature("obs:kindly:x", "X", "kg", "body", (), 1, 1),
    }
    need = boards._meta({"f": "obs:kindly:sleep.need", "t": "none"}, features)
    assert need["duration"] == 1 and need["clock"] is None
    assert boards._meta({"f": "obs:kindly:sleep.need", "t": "log"}, features)["duration"] is None
    assert boards._meta({"f": "obs:kindly:x", "t": "none"}, features)["duration"] is None


def test_a_yes_no_value_is_said_in_days_a_week():
    """request, 2026-12-12: "Trainingstag: seit 1.11. höher: im Schnitt 1 statt 0"."""
    from analysis.present import pattern_cards

    weekly = [(f"2026-{m:02d}-01", 0.1 if m < 11 else 0.6) for m in range(1, 13)]
    item = {"code": "derived:training_day", "kind": "change", "size": 1.0, "day": "2026-11-01"}
    cards = pattern_cards([{**item, "before": 0.14, "after": 0.57, "weekly": weekly}], _features())
    assert cards[0]["text"] == "seit 01.11.2026 häufiger: im Schnitt an 4 von 7 Tagen statt an 1 von 7 Tagen"


def test_an_explanation_shared_by_several_scores_appears_once():
    """request, 2026-12-12: "Garmin errechnet die Body Battery …" three times in one finding."""
    from analysis.present import discovery

    def item(y, effect):
        return {"x": "obs:kindly:mind.stress", "y": y, "lag": 1, "effect": effect, "low": effect - 0.1,
                "high": effect + 0.1, "p": 0.001, "n": 100, "q": 0.01, "stable": True}  # fmt: skip

    battery = [f"obs:kindly:body_battery.{key}" for key in ("max", "min", "drained")]
    result = {
        "significant": 4,
        "tested": 50,
        "findings": [item("obs:kindly:hrv.night_rmssd", -0.5)] + [item(code, -0.4) for code in battery],
    }
    page = discovery(result, _features())
    shown = [f for g in page["groups"] for f in g["shown"]] + page["weaker"]
    hrv = next(f for f in shown if f["second_code"] == "obs:kindly:hrv.night_rmssd")
    assert len(hrv["follows"]) == 3
    assert [bool(x["why"]) for x in hrv["follows"]] == [False, False, True]
    # the start page's widget: the sentence only, the explanation and the caveat stay on the page of the analyses
    from django.template.loader import render_to_string

    full = render_to_string("analysis/_sentence.html", {"f": hrv})
    brief = render_to_string("home/widgets/_connection.html", {"f": hrv})
    assert "Body Battery" in full and "zusammen vorkam" in full
    assert "Body Battery" not in brief and "zusammen vorkam" not in brief and "<strong>" in brief


def test_values_in_step_and_scores_are_one_finding():
    """request, 2026-12-09: steps and distance move in step; the sleep rating is computed from HRV and sleep."""
    from analysis.present import discovery

    def item(x, y, lag, effect):
        return {
            "x": x,
            "y": y,
            "lag": lag,
            "effect": effect,
            "low": effect - 0.1,
            "high": effect + 0.1,
            "p": 0.001,
            "n": 100,
            "q": 0.01,
            "stable": True,
        }

    result = {
        "significant": 4,
        "tested": 50,
        "twins": [["obs:loinc:41950-7", "obs:kindly:activity.distance", 0.97]],
        "findings": [
            item("obs:kindly:mind.stress", "obs:loinc:41950-7", 0, -0.5),
            item("obs:kindly:mind.stress", "obs:kindly:activity.distance", 0, -0.48),
            item("derived:cpap_share", "obs:kindly:hrv.night_rmssd", 0, -0.45),
            item("derived:cpap_share", "obs:kindly:sleep.score", 0, -0.4),
            item("obs:loinc:41950-7", "obs:kindly:activity.distance", 0, 0.97),
        ],
    }
    page = discovery(result, _features())
    shown = [f for g in page["groups"] for f in g["shown"]] + page["weaker"]
    steps = next(f for f in shown if "Schritte" in f["second"])
    assert steps["second"] == "Schritte und Strecke über den Tag" and steps["second_many"]
    assert not any(f["second"] == "Strecke über den Tag" for f in shown)
    hrv = next(f for f in shown if f["second_code"] == "obs:kindly:hrv.night_rmssd")
    assert [x["name"] for x in hrv["follows"]] == ["Schlafbewertung"] and hrv["follows"][0]["word"] == "niedriger"
    assert not any(f["second_code"] == "obs:kindly:sleep.score" for f in shown)
    assert any(f["pair"] == frozenset({"obs:loinc:41950-7", "obs:kindly:activity.distance"}) for f in page["expected"])
    assert page["twins"] == [["Strecke über den Tag", "Schritte"]] or page["twins"] == [
        ["Schritte", "Strecke über den Tag"]
    ]


def test_twins_are_found_in_the_data():
    rng = np.random.default_rng(3)
    steps = pd.Series(rng.normal(8000, 2000, 200))
    frame = pd.DataFrame({"a": steps, "b": steps * 0.0007 + rng.normal(0, 0.05, 200), "c": rng.normal(0, 1, 200)})
    assert [t[:2] for t in methods.twins(frame, ["a", "b", "c"])] == [["a", "b"]]


def test_a_value_that_is_only_the_season_is_not_paired():
    """ADR-0137: "Sonnenaufgang später, Schritte 2 Tage später niedriger: an etwa 100 von 100 Tagen".
    Sunrise is the season and nothing else: once the slow course over the year is taken out, nothing is left
    to compare, and dividing by that tiny rest made the strength huge."""
    rng = np.random.default_rng(11)
    index = pd.date_range("2024-08-01", periods=700, freq="D")
    day = np.arange(700)
    sunrise = 6.5 + 1.6 * np.cos(2 * np.pi * (day - 150) / 365.25)  # hours, smooth as the sun
    steps = 7000 - 600 * (sunrise - 6.5) + rng.normal(0, 1500, 700)  # fewer steps in the dark season, and noise
    frame = pd.DataFrame({"obs:kindly:weather.sunrise": sunrise, "obs:loinc:41950-7": steps}, index=index)
    from analysis.model import fit

    assert fit(frame["obs:loinc:41950-7"], frame["obs:kindly:weather.sunrise"].shift(2)) == "only_the_season"
    found = methods.discover(
        frame, {"obs:kindly:weather.sunrise": "environment", "obs:loinc:41950-7": "activity"}, 3, 0.1
    )
    assert found["findings"] == []


def test_suggestions_rest_in_circumstances_the_numbers_cannot_see(make_user, monkeypatch):
    """ADR-0179 ("150 Minuten Bewegung" is no advice for somebody who is ill): a suggestion rests
    while the person is ill, pregnant, just gave birth, works shifts or divides their energy, and the page says
    why instead of staying silent."""
    import pandas as pd
    from django.utils import timezone as tz

    from analysis import advice
    from core import circumstances as C

    today = pd.Timestamp(tz.localdate())
    days = pd.date_range(today - pd.Timedelta(days=6), today, freq="D")
    frame = pd.DataFrame(
        {advice.SLEEP: [6.2] * 7, advice.STEPS: [2000] * 7, advice.MODERATE: [5] * 7, advice.VIGOROUS: [0] * 7},
        index=days,
    )
    monkeypatch.setattr("analysis.data.matrix", lambda codes, since=None: frame)
    status = {
        "sleep": {"sri": 60},
        "normal": {"together": "…", "items": [{"code": "obs:loinc:40443-4", "attention": True}]},
    }

    def keys(*now):
        return [a.key for a in advice.for_person(status, frozenset(now))]

    everything = ["sleep_duration", "steps", "activity", "sleep_regularity", "recovery"]
    assert keys() == everything
    assert keys(C.ILL) == []  # rest comes first
    assert keys(C.RECOVERING) == ["sleep_duration", "sleep_regularity"]  # no "more exercise" in the week after
    assert keys(C.PREGNANT) == ["sleep_duration", "sleep_regularity"]
    assert keys(C.POSTPARTUM) == []
    assert keys(C.PACING) == ["sleep_duration", "sleep_regularity", "recovery"]  # never "more" for who paces
    assert keys(C.SHIFTS) == ["sleep_duration", "steps", "activity", "recovery"]
    assert keys(C.MINOR) == []
    # one sentence per circumstance that holds something back, none when nothing rests
    shown, notes = advice.suggest(status, frozenset({C.ILL, C.SHIFTS}))
    assert shown == [] and len(notes) == 2 and "krank" in notes[0] and "Schichten" in notes[1]
    assert len(advice.suggest(status, frozenset({C.PACING, C.SHIFTS}))[1]) == 2
    assert advice.suggest(status, frozenset())[1] == []
    fine = frame.assign(**{advice.STEPS: [9000] * 7, advice.MODERATE: [40] * 7})
    monkeypatch.setattr("analysis.data.matrix", lambda codes, since=None: fine)
    assert advice.suggest({}, frozenset({C.PACING})) == ([advice.BY_KEY["sleep_duration"]], [])
    # "What can help" names for each suggestion when it rests
    assert all(a.rests for a in advice.ALL) and "krank" in advice.BY_KEY["activity"].rests


def test_the_circumstances_come_from_what_the_person_noted(make_user):
    """ADR-0179: an open phase of being ill, the week after it, the phase of women's health, the shift plan, the
    topic of dividing one's energy and the year of birth; nothing concluded from measurements."""
    from datetime import timedelta

    from django.utils import timezone as tz

    from core import circumstances as C
    from core import profile
    from core.rls import subject_context
    from illness import service as illness
    from shifts import service as shifts
    from women import service as women

    user = make_user("cy@example.com", modules=["illness", "shifts", "cycle"])
    sid, today = user.subject_id, tz.localdate()
    with subject_context(sid):
        assert C.of(sid) == frozenset()
        assert illness.start(sid, today - timedelta(days=2))
        assert C.of(sid) == {C.ILL}
        assert illness.end(sid, today - timedelta(days=1))
        assert C.of(sid) == {C.RECOVERING}
        assert C.of(sid, today + timedelta(days=7)) == frozenset()  # eight days after the last day of being ill

        women.save_settings(sid, "pregnant", today + timedelta(days=100), None)
        assert C.PREGNANT in C.of(sid)
        women.save_settings(sid, "postpartum", None, today - timedelta(days=30))
        assert C.POSTPARTUM in C.of(sid) and C.PREGNANT not in C.of(sid)
        women.save_settings(sid, "postpartum", None, today - timedelta(days=100))
        assert C.POSTPARTUM not in C.of(sid)
        women.save_settings(sid, "cycle", None, None)

        shifts.set_shift(sid, today - timedelta(days=3), "early")
        assert C.SHIFTS not in C.of(sid, today + timedelta(days=8))  # always the same shift: a regular day
        shifts.set_shift(sid, today - timedelta(days=2), "night")
        assert C.SHIFTS in C.of(sid, today + timedelta(days=8))

    profile.store(sid, {"modules": ["energy", "diary"], "birth_year": today.year - 15})
    with subject_context(sid):
        assert {C.PACING, C.MINOR} <= C.of(sid, today + timedelta(days=8))


def test_other_advice_knows_the_circumstances_too(make_user, monkeypatch):
    """ADR-0179, the findings left open at first (request, 2026-12-14: "Setze alles um"): fever in pregnancy, the
    self-experiments, a medication that slows the pulse, and the sleep sentence of the start page."""
    from datetime import timedelta

    from django.utils import timezone as tz

    from analysis import advice
    from core import circumstances as C
    from core.rls import subject_context
    from goals import presets
    from health import assess
    from illness import service as illness
    from meds import service as meds
    from women import service as women

    user = make_user("ot@example.com", modules=["illness", "cycle", "meds", "stress", "sleepcare", "goals"])
    sid, today = user.subject_id, tz.localdate()
    on = {"stress", "sleepcare", "goals"}
    with subject_context(sid):
        assert {"walk", "fixed_wake"} <= {p.key for p in presets.offered(on)}
        illness.start(sid, today)
        assert not {"walk", "fixed_wake"} & {p.key for p in presets.offered(on)}
        assert "bed_for_sleep" in {p.key for p in presets.offered(on)}

        # 38.2 °C: no hint for everybody, but one in pregnancy
        monkeypatch.setattr(illness, "temperatures", lambda *a: [{"value": 38.2, "day": today}])
        assert "fever_pregnant" not in illness.warnings(sid, today) and "high_fever" not in illness.warnings(sid, today)
        women.save_settings(sid, "pregnant", today + timedelta(days=100), None)
        assert "fever_pregnant" in illness.warnings(sid, today)
        monkeypatch.setattr(illness, "temperatures", lambda *a: [{"value": 39.6, "day": today}])
        assert "fever_pregnant" in illness.warnings(sid, today) and "high_fever" not in illness.warnings(sid, today)

        meds.save(
            sid,
            None,
            {"name": "Synthetolol", "active": "Bisoprolol", "form": "tablet", "as_needed": False, "times": ["08:00"]},
        )
        assert C.PULSE_MEDS in C.of(sid)
    assert C.PULSE_MEDS in advice.QUIET["recovery"] and C.PULSE_MEDS not in advice.QUIET["steps"]

    short = {
        assess.SLEEP: {"state": "below", "aggregation": "avg7", "tone": "plain", "guideline": True, "value": "6 h"}
    }
    names = {assess.SLEEP: "Schlaf"}
    assert "7" in assess.statement(short, names)["notable"]
    assert assess.statement(short, names, frozenset({C.POSTPARTUM}))["link"] is None
