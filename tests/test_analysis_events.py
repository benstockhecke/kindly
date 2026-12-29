"""
Before and after known events, and the seasons, as recipes (ADR-0165). Synthetic data only.
"""

from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

pytestmark = pytest.mark.django_db(databases=["default", "data"])


class Source:
    """The daily matrix of synthetic values, in place of analysis.data."""

    def __init__(self, frame):
        self.frame = frame

    def matrix(self, codes=None, since=None):
        return self.frame if codes is None else self.frame[[c for c in codes if c in self.frame]]


def test_a_medication_started_is_an_event_with_its_name_on_the_page(make_user):
    from django.utils import translation

    from analysis import present, recipes
    from core.rls import subject_context

    user = make_user("alice@example.com")
    start = date(2026, 9, 1)
    index = pd.date_range(start - timedelta(days=200), start + timedelta(days=40), freq="D")
    rng = np.random.default_rng(3)
    pulse = 60 + rng.normal(0, 1.5, len(index))
    pulse[index >= pd.Timestamp(start)] -= 6  # lower after the start: synthetic
    frame = pd.DataFrame(
        {"obs:loinc:40443-4": pulse, "obs:loinc:93832-4": 420 + rng.normal(0, 30, len(index))}, index=index
    )
    with subject_context(user.subject_id):
        from meds.service import save

        save(
            user.subject_id,
            None,
            {"name": "Synthetol", "form": "tablet", "as_needed": False, "times": ["08:00"], "start": start},
        )
        features = {}
        _frame, result = recipes._events(Source(frame), {"days": 28}, features)
        [event] = result["events"]
        assert event["kind"] == "med_start" and event["day"] == start.isoformat()
        [pulse_row] = [r for r in event["values"] if r["code"] == "obs:loinc:40443-4"]
        assert pulse_row["unusual"] and pulse_row["change"] < -4
        sleep_row = next(r for r in event["values"] if r["code"] == "obs:loinc:93832-4")
        assert not sleep_row["unusual"]
        with translation.override("de"):
            [card] = present.event_cards(result, features, user.subject_id)
    assert "Synthetol" in card["title"] and len(card["unusual"]) == 1


def test_clock_time_is_turned_into_standard_time():
    from analysis.recipes import standard_time

    index = pd.date_range("2026-03-20", "2026-04-20", freq="D")
    summer, settling = standard_time(pd.DataFrame(index=index))
    assert summer[pd.Timestamp("2026-03-28")] == 0 and summer[pd.Timestamp("2026-03-30")] == 1
    assert settling[pd.Timestamp("2026-04-05")] and not settling[pd.Timestamp("2026-04-20")]


def test_the_seasons_say_why_they_cannot_answer_yet():
    from analysis import recipes

    index = pd.date_range("2026-01-01", periods=200, freq="D")
    frame = pd.DataFrame(
        {"obs:kindly:weather.daylight": np.linspace(8, 16, 200), "obs:loinc:93832-4": np.full(200, 420.0)}, index=index
    )
    _frame, result = recipes._seasons(Source(frame), {}, {})
    reasons = {p["key"]: p.get("reason") for p in result["pairs"]}
    assert reasons["daylight_sleep"] == "too_few_years" and reasons["sunrise_wake"] == "no_data"
