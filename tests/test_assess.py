"""
One assessment per value on every page, a statement of the day, therapy
connections with their hint, guarded patterns (ADR-0071). Synthetic values.
"""

from datetime import UTC, date, timedelta
from types import SimpleNamespace

import pytest
from django.utils import translation

from health import assess


def _concept(code, unit, decimals=0, domains=("vitals",)):
    return SimpleNamespace(code=code, unit=unit, decimals=decimals, domains=list(domains), name=code)


@pytest.fixture(autouse=True)
def german():
    with translation.override("de"):
        yield


def test_hours_as_hours_and_minutes():
    assert assess.duration(6.02) == "6 h 1 min"
    assert assess.duration(7.0) == "7 h"
    assert assess.duration(0.5) == "30 min"


def test_a_running_day_is_never_compared_with_whole_days():
    today = date(2026, 12, 5)
    steps = _concept(assess.STEPS, "/d", domains=("activity",))
    days = {today - timedelta(days=i): (8000 + (i % 5) * 300, "garmin") for i in range(1, 60)}
    days[today] = (83, "garmin")  # noon: the day has only begun
    found = assess.assess(steps, days, None, today)
    assert found["so_far"] == "83 Schritte"
    assert found["label"] == "Gestern" and found["value"] == "8.300 Schritte"
    assert found["state"] == "within"  # yesterday against whole days, not 83 against them


def test_values_with_a_personal_range_use_its_7_day_average():
    today = date(2026, 12, 5)
    sleep = _concept(assess.SLEEP, "h", 2, domains=("sleep",))
    days = {today - timedelta(days=i): (6.02 if i == 0 else 6.9, "garmin") for i in range(30)}
    normal = {"day": today.isoformat(), "value": 6.85, "low": 6.2, "high": 7.29, "state": "within"}
    found = assess.assess(sleep, days, normal, today)
    assert found["value"] == "6 h 51 min" and found["aggregation"] == "avg7"
    assert found["single"]["label"] == "Letzte Nacht" and found["single"]["value"] == "6 h 1 min"
    # the personal range and the recommendation in one sentence
    assert found["words"] == "in deinem üblichen Bereich"
    assert found["guideline"] == "unter den empfohlenen 7 Stunden oder mehr"
    assert "aber unter den empfohlenen 7 Stunden" in assess.sentence(sleep, found)


def test_words_not_arrows_and_colour_only_outside_the_range():
    assert assess.tone("within", assess.RESTING) == "neutral"
    assert assess.tone("above", assess.RESTING) == "attention"
    assert assess.tone("above", assess.HRV) == "good"
    assert assess.tone("above", "loinc:29463-7") == "neutral"  # weight: no good or bad side
    assert assess._words("above", assess.HRV) == "über deinem üblichen Bereich, meist ein gutes Zeichen"


def test_the_statement_of_the_day():
    within = {
        "state": "within",
        "tone": "neutral",
        "aggregation": "avg7",
        "guideline": None,
        "value": "",
        "label": "",
        "words": "in deinem üblichen Bereich",
    }
    calm = assess.statement({assess.HRV: within, assess.RESTING: within}, {})
    assert (
        calm["overall"] == "Deine Werte liegen in deinem üblichen Bereich."
        and calm["notable"] == "Heute fällt nichts auf."
    )
    short = {**within, "guideline": "unter …", "value": "6 h 51 min"}
    said = assess.statement({assess.HRV: within, assess.SLEEP: short}, {})
    assert said["notable"].startswith("Dein Schlaf war diese Woche kürzer als die empfohlenen 7 Stunden")
    high = {
        **within,
        "state": "above",
        "tone": "attention",
        "words": "über deinem üblichen Bereich",
        "value": "58 /min",
        "label": "7-Tage-Mittel",
    }
    said = assess.statement({assess.SLEEP: short, assess.RESTING: high}, {assess.RESTING: "Ruhepuls"})
    assert said["notable"].startswith("Ruhepuls: über deinem üblichen Bereich")  # by medical relevance, one thing only
    assert assess.statement({}, {}) is None
    # outside, but on the good side: no "several are outside … nothing stands out" (request, 2026-12-08
    good = {
        **within,
        "state": "above",
        "tone": "good",
        "words": "über deinem üblichen Bereich, meist ein gutes Zeichen",
    }
    said = assess.statement({assess.HRV: good, assess.RESTING: within}, {assess.HRV: "HRV"})
    assert said["overall"] == "" and "Heute fällt nichts auf" not in said["notable"]
    assert (
        said["notable"]
        == "Außerhalb deines üblichen Bereichs: HRV, in eine Richtung, die nicht auf ein Problem deutet."
    )


@pytest.mark.django_db
def test_therapy_connections_never_on_the_start_page():
    from analysis.data import feature_catalogue
    from analysis.present import discovery, highlights

    features = feature_catalogue()

    def item(x, y, effect):
        return {
            "x": x,
            "y": y,
            "lag": 0,
            "effect": effect,
            "low": effect - 0.1,
            "high": effect + 0.1,
            "p": 0.001,
            "q": 0.01,
            "n": 200,
            "stable": True,
        }

    page = discovery(
        {
            "significant": 2,
            "findings": [
                item("derived:cpap_share", "obs:kindly:hrv.night_rmssd", -0.5),
                item("obs:loinc:41950-7", "obs:kindly:stress.avg", -0.4),
            ],
        },
        features,
    )
    everything = highlights(page, 5)
    assert any(f["therapy"] for f in everything)
    assert not any(f["therapy"] for f in highlights(page, 5, therapy=False))


def test_patterns_ignore_the_settling_days_and_small_shifts():
    import numpy as np
    import pandas as pd

    from analysis import methods

    index = pd.date_range("2025-12-01", periods=200, freq="D")
    rng = np.random.default_rng(3)
    spo2 = np.r_[np.full(20, 94.0), np.full(180, 96.0)] + rng.normal(0, 0.3, 200)  # a jump at the start, 2 points
    pulse = np.r_[np.full(100, 58.0), np.full(100, 52.0)] + rng.normal(0, 0.8, 200)  # a real change of 6 beats
    frame = pd.DataFrame({"obs:kindly:spo2.avg": spo2, "obs:loinc:40443-4": pulse}, index=index)
    kinds = {f["code"]: f["kind"] for f in methods.notable_patterns(frame, list(frame.columns))}
    assert kinds.get("obs:kindly:spo2.avg") != "change"
    assert kinds["obs:loinc:40443-4"] == "change"


def test_clock_times():
    from analysis.features import clock

    assert clock(403) == "6:43" and clock(-30) == "23:30" and clock(515) == "8:35"


@pytest.mark.django_db
def test_my_values_with_only_the_key_values(make_user):
    """Someone with only the values at a glance saw "No values yet"."""
    from datetime import datetime, time
    from types import SimpleNamespace

    from django.utils import timezone

    from core.rls import subject_context
    from health.own import save
    from test_sharing import signed_in

    user = make_user("kim@example.com")
    client = signed_in("kim@example.com")
    today = timezone.localdate()
    with subject_context(user.subject_id):
        for i in range(1, 30):
            day = today - timedelta(days=i)
            save(
                SimpleNamespace(user=user),
                "activity",
                {"loinc:41950-7": 7000 + i * 10},
                datetime.combine(day, time(8)),
                warn=False,
            )
    found = client.get("/api/v1/health/values").json()
    assert [tile["short"] for tile in found["key"]] == ["Schritte"]  # at a glance, not the empty page


def test_no_change_of_level_next_to_a_new_device():
    import numpy as np
    import pandas as pd

    from analysis import methods

    index = pd.date_range("2025-06-01", periods=200, freq="D")
    rng = np.random.default_rng(5)
    pulse = np.r_[np.full(100, 58.0), np.full(100, 52.0)] + rng.normal(0, 0.8, 200)
    frame = pd.DataFrame({"obs:loinc:40443-4": pulse}, index=index)
    assert methods.notable_patterns(frame, list(frame.columns))[0]["kind"] == "change"
    device = (index[100] + pd.Timedelta(days=5)).date()  # the new watch came a few days after the jump
    found = methods.notable_patterns(frame, list(frame.columns), [device])
    assert all(f["kind"] != "change" for f in found)


@pytest.mark.django_db
def test_device_changes_from_the_records(make_user):
    from datetime import datetime

    from analysis.data import device_changes
    from conftest import db_role
    from core.rls import subject_context
    from sources.models import RawRecord

    user = make_user("dev@example.com")
    now = datetime(2026, 1, 1, tzinfo=UTC)

    from sources.sync import device_of

    def record(source, account, key, day, payload):  # the device as the import stores it (DA-29)
        RawRecord.objects.create(
            subject_id=user.subject_id,
            source=source,
            external_account_id=account,
            data_type="x",
            source_key=key,
            payload=payload,
            payload_sha256=key,
            first_seen_at=now,
            last_seen_at=now,
            occurred_at=datetime(2026, 1, day, tzinfo=UTC),
            device=device_of(payload),
        )

    with db_role("kindly_worker"), subject_context(user.subject_id):  # as in the worker, which runs the analyses
        record("garmin", "a", "1", 2, {"deviceId": 7})
        record("garmin", "a", "2", 3, {"deviceId": 7})
        record("garmin", "a", "3", 9, {"deviceId": 8})  # a new watch
        record("resmed", "SN1", "4", 4, {})
        record("resmed", "SN2", "5", 20, {})  # a second machine
        assert device_changes() == [date(2026, 1, 9), date(2026, 1, 20)]


def test_a_value_just_outside_its_range_never_reads_as_its_edge():
    """request, 2026-12-12: "38 ms, above your usual range (34 ms – 38 ms)"."""
    today = date(2026, 12, 5)
    hrv = _concept(assess.HRV, "ms", 0, domains=("sleep",))
    days = {today - timedelta(days=i): (38.0, "garmin") for i in range(30)}
    normal = {"day": today.isoformat(), "value": 38.4, "low": 34.1, "high": 38.2, "state": "above"}
    found = assess.assess(hrv, days, normal, today)
    assert found["value"] == "38,4 ms" and found["range"] == "34,1 ms – 38,2 ms"
    inside = {**normal, "value": 36.0, "state": "within"}
    assert assess.assess(hrv, days, inside, today)["range"] == "34 ms – 38 ms"  # inside: the usual decimals
