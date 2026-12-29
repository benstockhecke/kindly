"""
The common model (ADR-0015): catalogue, mappers, recomputation, precedence,
linking, laboratory entry, isolation and sharing. All data is synthetic.
"""

from datetime import UTC, date, datetime, timedelta

import pytest
from django.db import ProgrammingError, transaction
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from conftest import PASSWORD, app_page, db_role, login, sources_page, value_tile
from core.rls import ensure_subject, subject_context
from health import mapping
from health.catalog import CATALOG
from health.mapping import MAPPERS, map_pending
from health.models import Concept, Episode, EpisodeLink, Observation
from health.service import remap_subjects
from sharing.context import viewing
from sharing.models import Share
from sources.models import RawRecord
from sources.sync import payload_hash

pytestmark = pytest.mark.django_db

T0 = datetime(2026, 11, 20, 17, 0, tzinfo=UTC)

HEVY_WORKOUT = {
    "id": "synthetic-w1",
    "title": "Synthetic title",
    "description": "free text",
    "start_time": "2026-11-20T18:00:00+01:00",
    "end_time": "2026-11-20T19:00:00+01:00",
    "exercises": [
        {
            "title": "Bench Press",
            "exercise_template_id": "T1",
            "notes": "free text",
            "sets": [
                {"type": "warmup", "reps": 10, "weight_kg": 20},
                {"type": "normal", "reps": 8, "weight_kg": 60, "rpe": 8},
                {"type": "normal", "reps": 6, "weight_kg": 70},
            ],
        }
    ],
}
GARMIN_ACTIVITY = {
    "activityId": 1,
    "activityName": "Synthetic name",
    "ownerFullName": "Synthetic Person",
    "startLatitude": 52.5,
    "startTimeGMT": "2026-11-20 17:05:00",
    "startTimeLocal": "2026-11-20 18:05:00",
    "duration": 3300.0,
    "activityType": {"typeKey": "strength_training"},
    "averageHR": 112.0,
    "calories": 300.0,
    "totalSets": 2,
}
GARMIN_SLEEP = {
    "calendarDate": "2026-11-21",
    "sleepTimeSeconds": 25200,
    "deepSleepSeconds": 5400,
    "lightSleepSeconds": 14400,
    "remSleepSeconds": 5400,
    "awakeSleepSeconds": 600,
    "sleepStartTimestampGMT": 1763679600000,
    "sleepEndTimestampGMT": 1763706000000,
    "sleepScores": {"overall": {"value": 81}},
}
GARMIN_DAILY = {
    "calendarDate": "2026-11-21",
    "movement": {"steps": {"value": 9876}},
    "heartRate": {"restingValue": 52},
    "calories": {"burnedActive": 640},
    "intensityMinutes": {"moderate": 20, "vigorous": 5},
    "stress": {"avgLevel": -1},
}
GARMIN_DAILY_FULL = {
    "calendarDate": "2026-11-22",
    "movement": {"steps": {"value": 5000, "distanceInMeters": 3800.0, "goal": 8000}, "floorsAscended": {"value": 7}},
    "heartRate": {"restingValue": 50, "minValue": 46, "maxValue": 151},
    "calories": {"burnedActive": 500, "burnedResting": 1800, "burnedTotal": 2300, "consumedGoal": 2000},
    "stress": {
        "avgLevel": 31,
        "maxLevel": 92,
        "qualifier": "BALANCED",
        "restDurationInMillis": 6 * 3600000,
        "lowStressDurationInMillis": 5 * 3600000,
        "mediumStressDurationInMillis": 2 * 3600000,
        "highStressDurationInMillis": 1800000,
        "activityDurationInMillis": 3600000,
    },
    "bodyBattery": {"maxValue": 88, "minValue": 21, "chargedValue": 60, "drainedValue": 67},
    "respiration": {"avgValue": 14, "minValue": 9, "maxValue": 23},
    "pulseOx": {"avgValue": 95, "minValue": -1},
}
GARMIN_SLEEP_FULL = {
    **GARMIN_SLEEP,
    "avgSleepStress": 18.0,
    "avgHeartRate": 54.0,
    "averageRespirationValue": 13.5,
    "averageSpO2Value": 94.0,
    "lowestSpO2Value": 86,
    "awakeCount": 2,
    "napTimeSeconds": 1200,
    "sleepNeed": {"calendarDate": "2026-11-21", "actual": 480, "baseline": 460, "feedback": "SYNTHETIC"},
}
RESMED_DAILY = {
    "therapy_day": "2026-11-21",
    "values": {"Duration": 412.0, "AHI": 1.4, "OAI": 0.3, "CAI": 0.6, "Leak.95": 0.12, "MaskPress.95": 11.2},
}


def recent(payload):
    """A training payload moved to yesterday (the pages show the last year)."""
    import json

    shift = (timezone.localdate() - timedelta(days=1)) - date(2026, 11, 20)
    text = json.dumps(payload)
    for day in ("2026-11-21", "2026-11-20"):
        text = text.replace(day, (date.fromisoformat(day) + shift).isoformat())
    return json.loads(text)


def add(user, source, data_type, payload, key="1", role="kindly_owner", account="acc"):
    with db_role(role), subject_context(user.subject_id):
        return RawRecord.objects.create(
            subject_id=user.subject_id,
            source=source,
            external_account_id=account,
            data_type=data_type,
            source_key=key,
            payload=payload,
            payload_sha256=payload_hash(payload),
            occurred_at=T0,
            first_seen_at=timezone.now(),
            last_seen_at=timezone.now(),
        )


def translate(user, role="kindly_worker"):
    with db_role(role), subject_context(user.subject_id):
        return map_pending(RawRecord.objects.all())


def observations(user, role="kindly_owner"):
    with db_role(role), subject_context(user.subject_id):
        return {o.concept_id: o for o in Observation.objects.all()}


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


# --- Catalogue ---------------------------------------------------------------------------------


def test_catalogue_is_synced_and_consistent():
    codes = [c["code"] for c in CATALOG]
    assert len(codes) == len(set(codes))
    assert Concept.objects.filter(managed=True).count() == len(CATALOG)
    from health.domains import DOMAINS

    for concept in Concept.objects.all():
        assert concept.domains and set(concept.domains) <= set(DOMAINS), concept.code
        assert concept.system in {"loinc", "kindly"}
        if concept.plausible_min is not None and concept.plausible_max is not None:
            assert concept.plausible_min < concept.plausible_max


def test_unit_conversion():
    hba1c = Concept.objects.get(code="loinc:4548-4")
    assert hba1c.to_canonical(48, "mmol/mol") == pytest.approx(6.54, abs=0.01)  # IFCC 48 mmol/mol = NGSP 6.5 %
    glucose = Concept.objects.get(code="loinc:1558-6")
    assert glucose.to_canonical(5.5, "mmol/L") == pytest.approx(99.1, abs=0.1)
    vitamin_d = Concept.objects.get(code="loinc:62292-8")
    assert vitamin_d.to_canonical(75, "nmol/L") == pytest.approx(30.0, abs=0.1)
    assert glucose.to_canonical(90, "mg/dL") == 90


def test_every_mapper_names_existing_concepts(alice):
    """Run every mapper over synthetic data: all codes it produces exist."""
    samples = {
        ("hevy", "workouts"): HEVY_WORKOUT,
        ("garmin", "activities"): GARMIN_ACTIVITY,
        ("garmin", "sleep"): GARMIN_SLEEP,
        ("garmin", "daily_summaries"): GARMIN_DAILY,
        ("resmed", "daily"): RESMED_DAILY,
    }
    for (source, data_type), payload in samples.items():
        add(alice, source, data_type, payload, key=f"{source}-{data_type}")
    done, warnings = translate(alice)
    assert done == len(samples) and warnings == []
    known = set(Concept.objects.values_list("code", flat=True))
    assert set(observations(alice)) <= known
    assert {m.source for m in MAPPERS.values()} >= {"hevy", "garmin", "resmed", "kindly"}


# --- Mappers ------------------------------------------------------------------------------------


def test_hevy_workout(alice):
    add(alice, "hevy", "workouts", HEVY_WORKOUT)
    translate(alice)
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        episode = Episode.objects.get()
        values = {o.concept_id: o.value for o in episode.observations.all()}
    assert episode.kind_id == "kindly:episode.training" and episode.provenance == "app"
    assert episode.start == T0 and episode.end == T0 + timedelta(hours=1) and episode.day == date(2026, 11, 20)
    assert values == {
        "kindly:training.duration": 60,
        "kindly:training.sets": 3,
        "kindly:training.volume": 8 * 60 + 6 * 70,
    }
    assert "Synthetic title" not in str(episode.detail) and "free text" not in str(episode.detail)


def test_garmin_activity_leaves_out_personal_details(alice):
    add(alice, "garmin", "activities", GARMIN_ACTIVITY)
    translate(alice)
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        episode = Episode.objects.get()
    text = str(episode.detail)
    assert "Synthetic" not in text and "52.5" not in text
    assert episode.detail["activity"] == "strength_training"
    assert episode.end - episode.start == timedelta(seconds=3300)


def test_garmin_sleep_and_daily(alice):
    add(alice, "garmin", "sleep", GARMIN_SLEEP, key="s")
    add(alice, "garmin", "daily_summaries", GARMIN_DAILY, key="d")
    add(alice, "garmin", "sleep", {"calendarDate": "2026-11-22", "sleepTimeSeconds": None}, key="empty")
    translate(alice)
    values = observations(alice)
    assert values["loinc:93832-4"].value == 7
    assert values["kindly:sleep.deep"].value == 90
    assert values["loinc:41950-7"].value == 9876 and values["loinc:40443-4"].value == 52
    assert "kindly:stress.avg" not in values  # -1 means "not enough data"
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        assert Episode.objects.filter(kind_id="kindly:episode.sleep").count() == 1  # the empty night has none


def test_garmin_version_2_takes_every_number(alice):
    add(alice, "garmin", "daily_summaries", GARMIN_DAILY_FULL, key="d")
    add(alice, "garmin", "sleep", GARMIN_SLEEP_FULL, key="s")
    add(
        alice,
        "garmin",
        "hrv",
        {
            "hrvSummary": {
                "calendarDate": "2026-11-21",
                "lastNightAvg": 41,
                "lastNight5MinHigh": 70,
                "weeklyAvg": 44,
                "status": "BALANCED",
            }
        },
        key="h",
    )
    add(alice, "garmin", "hydration", {"calendarDate": "2026-11-21", "valueInML": 1500.0, "goalInML": 2000.0}, key="w")
    add(
        alice,
        "garmin",
        "activities",
        {
            **GARMIN_ACTIVITY,
            "maxHR": 160.0,
            "activityTrainingLoad": 80.5,
            "aerobicTrainingEffect": 2.8,
            "anaerobicTrainingEffect": 0.4,
            "elevationGain": 120.0,
            "differenceBodyBattery": -12,
            "hrTimeInZone_2": 600.0,
        },
        key="a",
    )
    assert translate(alice)[1] == []
    v = {code: o.value for code, o in observations(alice).items()}
    assert v["kindly:activity.distance"] == pytest.approx(3.8) and v["kindly:activity.floors"] == 7
    assert (v["kindly:hr.day_min"], v["kindly:hr.day_max"]) == (46, 151)
    assert (v["kindly:energy.resting"], v["kindly:energy.total"]) == (1800, 2300)
    assert (
        v["kindly:stress.max"] == 92
        and v["kindly:stress.rest_minutes"] == 360
        and v["kindly:stress.high_minutes"] == 30
    )
    assert v["kindly:body_battery.drained"] == 67 and v["kindly:respiration.min"] == 9
    assert v["kindly:spo2.avg"] == 95 and "kindly:spo2.min" not in v  # -1: no value
    assert v["kindly:sleep.stress"] == 18 and v["kindly:sleep.spo2_min"] == 86 and v["kindly:sleep.awake_count"] == 2
    assert v["kindly:sleep.nap"] == 20 and v["kindly:sleep.need"] == 480 and v["kindly:sleep.need_baseline"] == 460
    assert v["kindly:hrv.weekly_avg"] == 44 and v["kindly:hrv.night_5min_high"] == 70
    assert v["kindly:hydration.intake"] == 1500
    assert v["kindly:training.load"] == 80.5 and v["kindly:training.hr_zone2"] == 10
    assert v["kindly:training.body_battery_change"] == -12 and v["kindly:training.max_hr"] == 160
    known = set(Concept.objects.values_list("code", flat=True))
    assert set(v) <= known


def test_resmed_daily(alice):
    add(alice, "resmed", "daily", RESMED_DAILY)
    add(alice, "resmed", "daily", {"therapy_day": "2026-11-22", "values": {"Duration": 0, "AHI": 0}}, key="2")
    translate(alice)
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        unused = list(Observation.objects.filter(day=date(2026, 11, 22)).values_list("concept_id", flat=True))
        ahi = Observation.objects.get(concept_id="kindly:cpap.ahi")
    assert unused == ["kindly:cpap.usage"]  # a day without therapy has no AHI of 0
    assert ahi.value == 1.4 and ahi.provenance == "medical_device"


def test_implausible_values_are_warned_and_left_out(alice):
    add(alice, "hevy", "body_measurements", {"date": "2026-11-20", "weight_kg": 900, "fat_percent": 18})
    done, warnings = translate(alice)
    assert done == 1 and len(warnings) == 1 and "loinc:29463-7" in warnings[0]
    assert set(observations(alice)) == {"loinc:41982-0"}


# --- Recomputation --------------------------------------------------------------------------------


def test_translation_is_idempotent_and_follows_changes(alice, monkeypatch):
    record = add(alice, "hevy", "body_measurements", {"date": "2026-11-20", "weight_kg": 80})
    assert translate(alice)[0] == 1
    assert translate(alice)[0] == 0  # nothing pending
    first = observations(alice)["loinc:29463-7"].pk

    # Changed content: translated again, replacing the earlier result.
    payload = {"date": "2026-11-20", "weight_kg": 81}
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        RawRecord.objects.filter(pk=record.pk).update(payload=payload, payload_sha256=payload_hash(payload))
    assert translate(alice)[0] == 1
    assert [o.value for o in observations(alice).values()] == [81]

    # New mapper version: translated again.
    old = MAPPERS[("hevy", "body_measurements")]
    monkeypatch.setitem(
        MAPPERS, ("hevy", "body_measurements"), mapping.Mapper(old.source, old.data_type, old.version + 1, old.func)
    )
    assert translate(alice)[0] == 1
    assert observations(alice)["loinc:29463-7"].mapper == "hevy/body_measurements@2"
    assert observations(alice)["loinc:29463-7"].pk != first

    # Deleted at the source: its values disappear; restored: they come back.
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        RawRecord.objects.filter(pk=record.pk).update(deleted_at=timezone.now())
    assert translate(alice)[0] == 1 and observations(alice) == {}
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        RawRecord.objects.filter(pk=record.pk).update(deleted_at=None)
    assert translate(alice)[0] == 1 and len(observations(alice)) == 1


def test_a_failing_mapper_does_not_stop_the_others(alice, monkeypatch):
    def broken(payload, record):
        raise ValueError("synthetic")

    monkeypatch.setitem(MAPPERS, ("hevy", "body_measurements"), mapping.Mapper("hevy", "body_measurements", 1, broken))
    add(alice, "hevy", "body_measurements", {"date": "2026-11-20", "weight_kg": 80}, key="b")
    add(alice, "resmed", "daily", RESMED_DAILY, key="r")
    done, warnings = translate(alice)
    assert done == 2 and warnings == ["hevy/body_measurements: mapper failed"]
    assert "kindly:cpap.ahi" in observations(alice)
    assert translate(alice)[0] == 0  # not retried until the mapper changes


def test_remap_runs_for_every_subject_as_owner(alice, bob):
    add(alice, "resmed", "daily", RESMED_DAILY)
    add(bob, "resmed", "daily", RESMED_DAILY)
    with db_role("kindly_owner"):
        totals = remap_subjects()
        assert totals["records"] == 2 and totals["subjects"] >= 2
        assert remap_subjects()["records"] == 0
        assert remap_subjects(everything=True)["records"] == 2


def test_only_the_owner_role_lists_pseudonyms(alice, bob):
    from core.models import Subject

    for role in ("kindly_web", "kindly_worker"):
        with db_role(role):
            try:
                with transaction.atomic(using="data"):
                    count = Subject.objects.count()
            except ProgrammingError:
                count = 0  # no privilege at all: also fine
            assert count == 0, role


# --- Isolation and sharing --------------------------------------------------------------------------


def test_people_see_only_their_own_values(alice, bob):
    add(alice, "resmed", "daily", RESMED_DAILY)
    translate(alice)
    with subject_context(bob.subject_id):
        assert Observation.objects.count() == 0 and Episode.objects.count() == 0
    with subject_context(alice.subject_id):
        assert Observation.objects.count() == 6


def test_web_writes_the_model_only_for_own_entries(alice):
    add(alice, "resmed", "daily", RESMED_DAILY)
    concept = Concept.objects.get(code="kindly:cpap.ahi")
    with subject_context(alice.subject_id):
        record = RawRecord.objects.get()
        with pytest.raises(ProgrammingError), transaction.atomic(using="data"):
            Observation.objects.create(
                subject_id=alice.subject_id,
                raw_record=record,
                source="resmed",
                mapper="x",
                provenance="lab",
                day=date(2026, 11, 21),
                concept=concept,
                value=1,
                original_value=1,
            )
        with pytest.raises(ProgrammingError, match="permission denied"), transaction.atomic(using="data"):
            RawRecord.objects.filter(source="kindly").update(payload={"changed": True})  # not even own entries
        with pytest.raises(ProgrammingError), transaction.atomic(using="data"):
            RawRecord.objects.create(
                subject_id=alice.subject_id,
                source="garmin",
                external_account_id="x",
                data_type="sleep",
                source_key="forged",
                payload={},
                payload_sha256="0" * 64,
                first_seen_at=timezone.now(),
                last_seen_at=timezone.now(),
            )


def test_shared_values_follow_the_areas(alice, bob):
    add(alice, "resmed", "daily", RESMED_DAILY, key="r")  # sleep, breathing
    add(alice, "hevy", "body_measurements", {"date": "2026-11-20", "weight_kg": 80}, key="b")  # body
    translate(alice)
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        Share.objects.create(
            subject_id=alice.subject_id,
            grantee_id=bob.subject_id,
            grantee_hmac="0" * 64,
            label="Synthetic",
            role="doctor",
            domains=["breathing"],
            consent_version="share-consent/1",
        )
    with subject_context(bob.subject_id), viewing(alice.subject_id):
        shared = set(Observation.objects.filter(subject_id=alice.subject_id).values_list("concept_id", flat=True))
    assert "kindly:cpap.ahi" in shared and "loinc:29463-7" not in shared
    with subject_context(bob.subject_id):  # outside the viewing context: nothing
        assert Observation.objects.filter(subject_id=alice.subject_id).count() == 0


# --- Precedence and linking --------------------------------------------------------------------------


def test_precedence_prefers_the_more_reliable_source():
    from health.series import per_day

    day = date(2026, 11, 20)

    def row(source, provenance, value):
        return {"concept_id": "c", "day": day, "value": value, "source": source, "provenance": provenance}

    wearable, lab, self_stated = row("watch", "wearable", 1), row("lab", "lab", 2), row("me", "self", 3)
    assert per_day([self_stated, wearable, lab])["c"][day] == (2, "lab")
    assert per_day([self_stated, wearable])["c"][day] == (1, "watch")


def test_trainings_from_two_sources_are_linked_and_can_be_separated(alice):
    hevy = add(alice, "hevy", "workouts", recent(HEVY_WORKOUT), key="h")
    garmin = add(alice, "garmin", "activities", recent(GARMIN_ACTIVITY), key="g")
    add(
        alice,
        "garmin",
        "activities",
        recent({**GARMIN_ACTIVITY, "startTimeGMT": "2026-11-21 07:00:00", "startTimeLocal": "2026-11-21 08:00:00"}),
        key="g2",
    )
    translate(alice)
    client = lab_client()
    # the page is the app's (ADR-0162); its data come from the API
    page = client.get(reverse("health:trainings")).content.decode()
    assert 'id="app"' in page and '"frame": "training"' in page

    def listed():
        return client.get("/api/v1/health/trainings").json()

    found = listed()
    assert found["method"]["version"] >= 1 and len(found["trainings"]) == 2  # the pair, and one on its own
    training = next(t for t in found["trainings"] if t["linked"])
    assert sorted(training["records"]) == sorted([hevy.pk, garmin.pk])
    assert len(training["members"]) == 2 and {p["source"].split(" ")[0] for p in training["parts"]} == {
        "Garmin",
        "Hevy",
    }
    assert training["start"].endswith(("Z", "+00:00")) and any(p["values"] for p in training["parts"])
    for value in (v for p in training["parts"] for v in p["values"]):
        assert isinstance(value["value"], float) and value["name"]  # raw; the app writes it
    # taking a recording out, over the API as the page's "Correct" does
    sent = client.post(
        "/api/v1/health/trainings/separate",
        {"record": hevy.pk, "members": [hevy.pk, garmin.pk]},
        content_type="application/json",
    )
    assert sent.json() == {"done": True}
    with db_role("kindly_owner"):
        remap_subjects(everything=True)  # a decision survives recomputation
        with subject_context(alice.subject_id):
            link = EpisodeLink.objects.get()
    assert (link.first_id, link.second_id, link.decision, link.kind) == (
        *sorted((hevy.pk, garmin.pk)),
        "rejected",
        "training",
    )
    apart = listed()["trainings"]
    assert len(apart) == 3 and all(len(t["members"]) == 1 and not t["linked"] for t in apart)
    joined = client.post(
        "/api/v1/health/trainings/join", {"groups": [[hevy.pk], [garmin.pk]]}, content_type="application/json"
    )
    assert joined.json() == {"done": True} and len(listed()["trainings"]) == 2
    refused = client.post(
        "/api/v1/health/trainings/separate", {"record": 999999, "members": [hevy.pk]}, content_type="application/json"
    )
    assert refused.status_code == 404  # only one's own recordings


# --- Linking methods (pure functions, ADR-0016) ----------------------------------------------------


def ep(record, source, start, end, day=None, kind="kindly:episode.cpap"):
    from types import SimpleNamespace

    start = datetime.fromisoformat(start).replace(tzinfo=UTC) if start else None
    end = datetime.fromisoformat(end).replace(tzinfo=UTC) if end else None
    return SimpleNamespace(
        raw_record_id=record, source=source, start=start, end=end, kind_id=kind, day=day or (end or start).date()
    )


class Choice:
    def __init__(self, method, **params):
        self.method, self.params = method, params


def records(groups):
    return [g.records for g in groups]


WATCH = ep(1, "garmin", "2026-11-20T22:30", "2026-11-21T05:45", kind="kindly:episode.sleep")
MASK_1 = ep(2, "resmed", "2026-11-20T22:10", "2026-11-21T01:00")
MASK_2 = ep(3, "resmed", "2026-11-21T02:30", "2026-11-21T06:00")  # 90 minutes without mask
NAP = ep(4, "resmed", "2026-11-21T13:00", "2026-11-21T13:40")


def test_time_window_joins_a_night_and_keeps_the_nap_apart():
    from health.linking import KINDS, resolve

    sleep = KINDS["sleep"]
    groups = resolve(sleep, [WATCH, MASK_1, MASK_2, NAP])  # default: time window, 60 minutes
    assert records(groups) == [[4], [1, 2, 3]]
    assert [g.main for g in groups] == [False, True]  # the night is the main sleep, the afternoon a nap
    assert records(resolve(sleep, [MASK_1, MASK_2], Choice("window", gap=60))) == [[3], [2]]  # gap too large
    assert records(resolve(sleep, [MASK_1, MASK_2], Choice("window", gap=90))) == [[2, 3]]


def test_overlap_wake_day_and_none():
    from health.linking import KINDS, resolve

    sleep = KINDS["sleep"]
    assert records(resolve(sleep, [WATCH, MASK_1, MASK_2, NAP], Choice("overlap", min_overlap=50))) == [[4], [1, 2, 3]]
    assert records(resolve(sleep, [MASK_1, MASK_2], Choice("overlap", min_overlap=50))) == [[3], [2]]  # same source
    assert records(resolve(sleep, [WATCH, MASK_1, MASK_2, NAP], Choice("wake_day"))) == [[1, 2, 3, 4]]
    assert len(resolve(sleep, [WATCH, MASK_1, MASK_2, NAP], Choice("none"))) == 4


def test_own_decisions_win_over_the_method():
    from health.linking import KINDS, resolve

    sleep = KINDS["sleep"]
    episodes = [WATCH, MASK_1, MASK_2, NAP]
    split = resolve(sleep, episodes, decisions=[(1, 3, "rejected"), (2, 3, "rejected")])
    assert records(split) == [[4], [3], [1, 2]]
    assert [g.main for g in split] == [False, True, True]  # taken out but at the same time: same night, no nap
    assert records(resolve(sleep, episodes, decisions=[(1, 4, "joined")])) == [[1, 2, 3, 4]]
    # joined with the night, then the second mask interval taken out again
    both = [(1, 4, "joined"), (1, 3, "rejected"), (2, 3, "rejected"), (3, 4, "rejected")]
    assert records(resolve(sleep, episodes, decisions=both)) == [[3], [1, 2, 4]]


def test_stored_choices_cannot_break_a_method():
    from health.linking import KINDS, chosen

    sleep = KINDS["sleep"]
    assert chosen(sleep, Choice("window", gap=9999))[1] == {"gap": 240}
    assert chosen(sleep, Choice("window", gap="x"))[1] == {"gap": 60}
    assert chosen(sleep, Choice("unknown"))[0].key == "window"
    assert chosen(KINDS["training"], Choice("wake_day"))[0].key == "overlap"  # not offered for trainings


# --- Nights (watch and CPAP) ----------------------------------------------------------------------------


def night_payloads(wake=None):
    """A synthetic night (default: two days ago): the watch 22:30-05:30 UTC and
    the CPAP with two mask-on intervals; the CPAP's day starts at 12:00 local."""
    wake = wake or timezone.localdate() - timedelta(days=2)
    evening = wake - timedelta(days=1)
    asleep = datetime.combine(evening, datetime.min.time(), tzinfo=UTC) + timedelta(hours=22, minutes=30)
    watch = {
        **GARMIN_SLEEP,
        "calendarDate": wake.isoformat(),
        "sleepStartTimestampGMT": int(asleep.timestamp() * 1000),
        "sleepEndTimestampGMT": int((asleep + timedelta(hours=7)).timestamp() * 1000),
    }
    cpap = {
        **RESMED_DAILY,
        "therapy_day": evening.isoformat(),
        "day_starts": f"{evening.isoformat()}T12:00:00",
        "values": {**RESMED_DAILY["values"], "MaskOn": [600, 840, -1], "MaskOff": [820, 1110, -1]},
    }
    return wake, watch, cpap


def test_resmed_gives_the_mask_on_intervals(alice):
    wake, _, cpap = night_payloads(date(2026, 11, 21))  # fixed: no clock change in this night
    add(alice, "resmed", "daily", cpap)
    translate(alice)
    with subject_context(alice.subject_id):
        episodes = list(Episode.objects.filter(kind_id="kindly:episode.cpap").order_by("start"))
        assert Observation.objects.filter(concept_id="kindly:cpap.ahi").get().day == wake - timedelta(days=1)
    assert [e.day for e in episodes] == [wake, wake]  # the day of waking up, like the watch
    local = [timezone.localtime(e.start).strftime("%H:%M") for e in episodes]
    assert local == ["22:00", "02:00"] and episodes[0].end - episodes[0].start == timedelta(minutes=220)


def test_nights_page_links_watch_and_cpap(alice):
    wake, watch, cpap = night_payloads()
    garmin = add(alice, "garmin", "sleep", watch, key="s")
    resmed = add(alice, "resmed", "daily", cpap, key="r")
    translate(alice)
    client = lab_client()
    # the page is the app's (ADR-0162); its data come from the API
    assert 'id="app"' in client.get(reverse("health:nights")).content.decode()

    def listed():
        return client.get("/api/v1/health/nights").json()

    def send(what, body):
        return client.post(f"/api/v1/health/nights/{what}", body, content_type="application/json")

    found = listed()
    assert found["has_cpap"] and found["total"] == 1 and found["days"] == 120 and found["method"]["version"] >= 1
    night = found["nights"][0]
    assert night["day"] == wake.isoformat() and night["main"] and night["join_with"] is None
    assert sorted(night["records"]) == sorted([garmin.pk, resmed.pk]) and len(night["members"]) == 2
    by_source = {part["source"].split(" ")[0]: part for part in night["parts"]}
    assert set(by_source) == {"Garmin", "ResMed"}
    assert by_source["Garmin"]["minutes"] == 420 and len(by_source["ResMed"]["intervals"]) == 2
    assert by_source["Garmin"]["intervals"][0]["start"].endswith(("Z", "+00:00"))  # raw times; the app formats
    ahi = next(v for v in by_source["ResMed"]["values"] if "AHI" in v["name"])
    assert isinstance(ahi["value"], float) and ahi["duration"] is None and ahi["clock"] is None
    assert any(v["duration"] for v in by_source["Garmin"]["values"])  # sleep duration: the app writes "7 h"
    # taking the CPAP's recording out and joining it again, as the page's "Correct" does
    assert send("separate", {"record": resmed.pk, "members": [garmin.pk, resmed.pk]}).json() == {"done": True}
    apart = listed()
    assert apart["total"] == 2 and all(len(n["members"]) == 1 for n in apart["nights"])
    assert send("join", {"groups": [[garmin.pk], [resmed.pk]]}).json() == {"done": True}
    assert listed()["total"] == 1
    # only a person's own recordings: a foreign or unknown id changes nothing
    assert send("separate", {"record": 999999, "members": [garmin.pk]}).status_code == 404
    assert send("join", {"groups": [[garmin.pk], [999999]]}).status_code == 404
    assert send("join", {"groups": [[garmin.pk]]}).status_code == 404
    assert send("join", {"groups": "x"}).status_code == 422
    # the old forms still serve the trainings' page
    client.post(reverse("health:separate"), {"kind": "sleep", "record": resmed.pk, "member": [garmin.pk, resmed.pk]})
    assert listed()["total"] == 2
    client.post(reverse("health:join"), {"kind": "sleep", "group": [str(garmin.pk), str(resmed.pk)]})
    assert listed()["total"] == 1
    with subject_context(alice.subject_id):
        assert EpisodeLink.objects.get().decision == "joined"


def choose_linking(client, kind, method, **params):
    """As the app's linking page stores a method (PUT /api/v1/health/linking/<kind>)."""
    return client.put(
        f"/api/v1/health/linking/{kind}", {"method": method, "params": params}, content_type="application/json"
    )


def move_source(client, area, move, source=""):
    return client.post(
        "/api/v1/health/source-order", {"area": area, "source": source, "move": move}, content_type="application/json"
    )


def test_linking_settings(alice):
    from health.models import LinkingChoice

    client = lab_client()
    assert '"frame": "linking"' in client.get(reverse("health:linking")).content.decode()  # the app's page
    shown = client.get("/api/v1/health/linking").json()["sections"]
    sleep = next(s for s in shown if s["kind"] == "sleep")
    assert sleep["default"] == "window" and [o["selected"] for o in sleep["options"]].count(True) == 1
    window = next(o for o in sleep["options"] if o["key"] == "window")
    assert window["params"][0]["name"] == "gap" and window["params"][0]["minimum"] < window["params"][0]["maximum"]
    stored = choose_linking(client, "sleep", "window", gap=30).json()
    assert stored["saved"] is True and stored["said"][0]["level"] == "success"
    refused = choose_linking(client, "sleep", "window", gap=999).json()  # out of range: said, nothing stored
    assert refused["saved"] is False and refused["said"][0]["level"] == "error"
    with subject_context(alice.subject_id):
        choice = LinkingChoice.objects.get()
    assert (choice.kind, choice.method, choice.params) == ("sleep", "window", {"gap": 30})
    assert choose_linking(client, "sleep", "unknown").status_code == 404
    assert choose_linking(client, "weather", "none").status_code == 404
    choose_linking(client, "sleep", "none")
    with subject_context(alice.subject_id):
        assert LinkingChoice.objects.get().method == "none"


def test_nobody_decides_about_someone_elses_recordings(alice, bob):
    _, watch, cpap = night_payloads()
    garmin = add(alice, "garmin", "sleep", watch, key="s")
    resmed = add(alice, "resmed", "daily", cpap, key="r")
    translate(alice)
    other = Client()
    login(other, "bob@example.com")
    data = {"kind": "sleep", "record": resmed.pk, "member": [garmin.pk, resmed.pk]}
    assert other.post(reverse("health:separate"), data).status_code == 404
    other.post(reverse("health:join"), {"kind": "sleep", "group": [str(garmin.pk), str(resmed.pk)]})
    with subject_context(alice.subject_id):
        assert EpisodeLink.objects.count() == 0


def test_shares_see_the_owners_way_of_linking(alice, bob):
    from health.models import LinkingChoice

    client = lab_client()
    choose_linking(client, "sleep", "none")
    choose_linking(client, "training", "none")
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        Share.objects.create(
            subject_id=alice.subject_id,
            grantee_id=bob.subject_id,
            grantee_hmac="0" * 64,
            label="Synthetic",
            role="therapist",
            domains=["sleep"],
            consent_version="share-consent/1",
        )
    with subject_context(bob.subject_id), viewing(alice.subject_id):
        assert set(LinkingChoice.objects.values_list("kind", flat=True)) == {"sleep"}
    with subject_context(bob.subject_id):
        assert LinkingChoice.objects.count() == 0


# --- Laboratory values -----------------------------------------------------------------------------------


def lab_client():
    client = Client()
    login(client, "alice@example.com")
    return client


def test_enter_change_and_delete_a_laboratory_value(alice):
    client = lab_client()
    assert client.get(reverse("health:lab_new")).status_code == 200
    response = client.post(
        reverse("health:lab_new"),
        {
            "concept": "loinc:1558-6",
            "value": "5,5",
            "unit": "mmol/L",
            "sampled_on": "2026-11-20",
            "sampled_time": "08:15",
            "reference_low": "3,9",
            "reference_high": "5,6",
            "lab": "Synthetic lab",
        },
    )
    assert response.status_code == 302, response.content.decode()[:2000]
    with subject_context(alice.subject_id):
        record = RawRecord.objects.get(source="kindly")
        o = Observation.objects.get()
    assert o.value == pytest.approx(99.1, abs=0.1) and o.original_value == 5.5 and o.original_unit == "mmol/L"
    assert o.provenance == "lab" and o.day == date(2026, 11, 20)
    assert o.start == datetime(2026, 11, 20, 7, 15, tzinfo=UTC) and o.tz == "Europe/Berlin"
    assert o.detail["reference_high"] == pytest.approx(100.9, abs=0.1)
    assert client.get(reverse("health:lab")).status_code == 200

    response = client.post(
        reverse("health:lab_edit", args=[record.pk]),
        {
            "concept": "loinc:1558-6",
            "value": "92",
            "unit": "mg/dL",
            "sampled_on": "2026-11-20",
        },
    )
    assert response.status_code == 302
    with subject_context(alice.subject_id):
        assert [x.value for x in Observation.objects.all()] == [92]
        replaced = RawRecord.objects.get()  # the change replaced the record
    assert replaced.pk != record.pk and replaced.first_seen_at == record.first_seen_at

    assert client.post(reverse("health:lab_delete", args=[replaced.pk])).status_code == 302
    with subject_context(alice.subject_id):
        assert RawRecord.objects.count() == 0 and Observation.objects.count() == 0


def test_implausible_laboratory_value_is_refused(alice):
    client = lab_client()
    response = client.post(
        reverse("health:lab_new"),
        {
            "concept": "loinc:1558-6",
            "value": "99",
            "unit": "mmol/L",
            "sampled_on": "2026-11-20",
        },
    )
    assert response.status_code == 302 and "/lab/new/" in response.url  # back to the form, the error as a message
    assert "plausibel" in client.get(response.url).content.decode()
    with subject_context(alice.subject_id):
        assert RawRecord.objects.count() == 0


def test_one_sided_range_and_readable_units(alice):
    client = lab_client()
    response = client.post(
        reverse("health:lab_new"),
        {
            "concept": "loinc:2498-4",
            "value": "20",
            "unit": "umol/L",
            "sampled_on": "2026-11-20",
            "reference_high": "30",
        },
    )
    assert response.status_code == 302, response.content.decode()[:2000]
    with subject_context(alice.subject_id):
        o = Observation.objects.get()
    assert o.value == pytest.approx(111.7) and o.detail == {"reference_high": pytest.approx(167.55)}
    listed = client.get("/api/v1/health/lab").json()["rows"]
    assert listed[0]["entered"] == "20 µmol/L" and listed[0]["reference"] == "< 30 µmol/L" and listed[0]["flag"] == ""
    assert listed[0]["edit"] == reverse("health:lab_edit", args=[listed[0]["id"]]) and listed[0]["name"]
    form = client.get("/api/v1/health/lab-form?concept=loinc:11054-4").json()
    assert form["units"] == [{"value": "{ratio}", "label": "–"}]  # stored as UCUM, shown without a unit
    assert form["stored_as"] == ""  # a ratio has no other units: nothing is converted
    form = client.get("/api/v1/health/lab-form?concept=loinc:2498-4").json()
    assert form["stored_as"] and "µg/dL" in [u["label"] for u in form["units"]]


def test_unit_labels():
    from django.utils import translation

    from health.units import label

    assert label("ug/dL") == "µg/dL" and label("10*3/uL") == "10³/µL" and label("mg/dL") == "mg/dL"
    assert label("{ratio}") == label("1") == label("") == label(None) == ""
    with translation.override("de"):
        assert label("mL/min/{1.73_m2}") == "mL/min/1,73 m²"


def test_nobody_changes_someone_elses_laboratory_value(alice, bob):
    client = lab_client()
    client.post(
        reverse("health:lab_new"),
        {"concept": "loinc:2093-3", "value": "180", "unit": "mg/dL", "sampled_on": "2026-11-20"},
    )
    with subject_context(alice.subject_id):
        pk = RawRecord.objects.get().pk
    other = Client()
    login(other, "bob@example.com")
    assert other.get(reverse("health:lab_edit", args=[pk])).status_code == 404
    assert other.post(reverse("health:lab_delete", args=[pk])).status_code == 404
    with subject_context(alice.subject_id):
        assert RawRecord.objects.count() == 1


def test_pages_render(alice):
    add(alice, "resmed", "daily", RESMED_DAILY)
    translate(alice)
    client = lab_client()
    assert "AHI" in app_page(client, "health:index", "/api/v1/health/values")
    assert client.get(reverse("health:concept", args=["kindly:cpap.ahi"])).status_code == 200
    assert client.get(reverse("health:concept", args=["loinc:2093-3"])).status_code == 404  # no values
    assert client.get(reverse("health:lab")).status_code == 200


def test_my_values_shows_night_values_and_daily_series(alice):

    add(alice, "garmin", "sleep", recent(GARMIN_SLEEP), key="s")
    add(alice, "garmin", "activities", recent(GARMIN_ACTIVITY), key="a1")
    add(
        alice,
        "garmin",
        "activities",
        recent({**GARMIN_ACTIVITY, "activityId": 2, "startTimeGMT": "2026-11-20 19:00:00", "duration": 1200.0}),
        key="a2",
    )
    add(alice, "hevy", "workouts", recent(HEVY_WORKOUT), key="h")  # the same training again, from the app
    translate(alice)
    client = lab_client()
    assert '"frame": "values"' in client.get(reverse("health:index")).content.decode()  # the app's page (ADR-0162)
    found = client.get("/api/v1/health/values").json()
    assert "loinc:93832-4" in [tile["code"] for tile in found["key"]]  # at a glance; night values were missing before
    sleep = value_tile(client, "loinc:93832-4")
    assert (
        sleep["short"] == "Schlafdauer" and sleep["chart"]["series"][0][1] == 7.0 and sleep["chart"]["duration"] == 60
    )
    # two watch trainings on one day add up; the app's copy of the same training is not added on top
    series = value_tile(client, "kindly:training.duration")["chart"]["series"]
    assert series == [[series[0][0], 75.0]]
    shell = client.get(reverse("health:concept", args=["loinc:93832-4"])).content.decode()
    assert '"frame": "value"' in shell and "js/values.js" in shell and 'id="axis-setup"' in shell  # the chart's script
    detail = client.get("/api/v1/health/values/loinc:93832-4").json()
    assert detail["name"] == "Schlafdauer" and detail["summary"]["count"] == 1 and detail["summary"]["low"] == "7 h"
    assert detail["chart"]["series"] == [[detail["rows"][0]["day"], 7.0]] and detail["chart"]["code"] == "loinc:93832-4"
    assert detail["rows"][0]["value"] == "7 h" and detail["rows"][0]["mark"]["label"].startswith("Garmin")
    assert detail["back"] == reverse("health:index") and detail["summary"]["recent"] is None  # fewer than three values
    training = client.get("/api/v1/health/values/kindly:training.duration").json()
    assert training["rows"][0]["value"].startswith("1 h 15") or "75" in training["rows"][0]["value"]
    # a value the person has nothing of, or no value at all: not found, on the page and in the API
    assert client.get("/api/v1/health/values/loinc:2093-3").status_code == 404
    assert client.get("/api/v1/health/values/no-such").status_code == 404
    assert client.get(reverse("health:concept", args=["no-such"])).status_code == 404


def test_the_own_entries_source_is_not_a_data_source(alice):
    client = lab_client()
    client.post(reverse("account_reauthenticate"), {"password": PASSWORD})
    assert client.get(reverse("sources:connect", args=["kindly"])).status_code == 404
    assert "kindly/connect" not in sources_page(client)


# --- Administration of the catalogue ---------------------------------------------------------------


def admin_client(make_user, totp_for):
    from django.contrib.auth.models import Permission

    admin = make_user("admin@example.com", staff=True)
    admin.user_permissions.add(
        *Permission.objects.filter(content_type__app_label="health", codename__in=["view_concept", "change_concept"])
    )
    code, _secret = totp_for(admin)
    client = Client()
    login(client, "admin@example.com")
    client.post(reverse("mfa_authenticate"), {"code": code()})
    return client


def test_catalogue_administration(make_user, totp_for):
    client = admin_client(make_user, totp_for)
    # 50 a page (ADR-0152): found with the search
    assert "HbA1c" in client.get(reverse("administration:catalog"), {"q": "HbA1c"}).content.decode()
    assert client.get(reverse("administration:catalog_edit", args=["loinc:4548-4"])).status_code == 403
    response = client.post(
        reverse("administration:catalog_new"),
        {
            "code": "kindly:lab.synthetic",
            "name_de": "Synthetischer Wert",
            "name_en": "Synthetic value",
            "unit": "mg/dL",
            "decimals": "1",
            "plausible_min": "0",
            "plausible_max": "10",
            "domains": ["lab"],
            "lab_entry": "on",
        },
    )
    assert response.status_code == 302, response.content.decode()[:2000]
    concept = Concept.objects.get(code="kindly:lab.synthetic")
    assert not concept.managed and concept.entry_group == "lab"
    response = client.post(
        reverse("administration:catalog_edit", args=["kindly:lab.synthetic"]),
        {
            "name_de": "Anders",
            "name_en": "Other",
            "unit": "mg/dL",
            "decimals": "0",
            "domains": ["lab"],
        },
    )
    assert response.status_code == 302
    concept.refresh_from_db()
    assert concept.name_de == "Anders" and concept.entry_group == ""


def test_administration_accounts_do_not_see_values(make_user, totp_for):
    client = admin_client(make_user, totp_for)
    assert client.get(reverse("health:index")).status_code in (302, 403)


def test_export_contains_the_values(alice):

    add(alice, "resmed", "daily", RESMED_DAILY)
    translate(alice)
    client = lab_client()
    client.post(reverse("account_reauthenticate"), {"password": PASSWORD})
    from conftest import exported

    data, _ = exported(client, alice)
    assert {v["concept_id"] for v in data["values"]} >= {"kindly:cpap.ahi", "kindly:cpap.usage"}
    assert data["linking_choices"] == [] and data["linking_decisions"] == []


def test_month_calendar(alice, bob):
    add(alice, "garmin", "daily_summaries", GARMIN_DAILY, key="d1")
    add(alice, "garmin", "daily_summaries", GARMIN_DAILY_FULL, key="d2")
    add(bob, "garmin", "daily_summaries", {**GARMIN_DAILY, "heartRate": {"restingValue": 77}}, key="d")
    translate(alice)
    translate(bob)
    client = lab_client()
    assert '"frame": "month"' in client.get(reverse("health:month"), {"m": "2026-11"}).content.decode()  # the app's

    def month(who=client, text="2026-11"):
        return who.get(f"/api/v1/health/month/{text}").json()

    def cells(found):
        return [v for week in found["weeks"] for day in week["days"] for v in day["values"]]

    found = month()
    assert found["first"] == "2026-11-01" and found["previous"] == "2026-10-01" and found["shown"] is True
    assert {"Ruhepuls"} <= {v["name"] for v in cells(found)} and "9.876" in {v["value"] for v in cells(found)}
    assert "77" not in {v["value"] for v in cells(found)}  # nobody else's values
    assert len(found["weekdays"]) == 7 and all(len(week["days"]) == 7 for week in found["weeks"])
    # the week of 21 and 22 November: resting heart rate 52 and 50 on average 51, over 2 days
    week = next(w for w in found["weeks"] if w["number"] == 47)
    pulse = next(v for v in week["average"] if v["name"] == "Ruhepuls")
    assert pulse["value"] == "51" and pulse["count"] == 2
    add(alice, "garmin", "sleep", GARMIN_SLEEP, key="s")  # 7 hours, shown as hours and minutes
    translate(alice)

    def choose(codes, who=client):
        return who.put("/api/v1/health/month-values", {"codes": codes}, content_type="application/json")

    assert choose(["loinc:93832-4"]).json() == {"codes": ["loinc:93832-4"]}
    assert {("7:00", "h")} <= {(v["value"], v["unit"]) for v in cells(month())}
    # a choice of values is kept in the account (another login, another device, sees it), other codes are left out
    assert choose(["loinc:40443-4", "nonsense"]).json() == {"codes": ["loinc:40443-4"]}
    again = month(who=lab_client())
    assert "9.876" not in {v["value"] for v in cells(again)} and {v["name"] for v in cells(again)} == {"Ruhepuls"}
    assert [c["code"] for c in again["available"] if c["checked"]] == ["loinc:40443-4"]
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        from health.models import MonthView

        assert MonthView.objects.get().codes == ["loinc:40443-4"]
    with db_role("kindly_owner"), subject_context(bob.subject_id):
        assert not MonthView.objects.exists()  # nobody else's choice
    # nothing in the future; a broken month falls back to this one
    this_month = timezone.localdate().replace(day=1).isoformat()
    assert month(text="2999-01")["first"] == this_month and month(text="2999-01")["following"] is None
    assert month(text="x")["first"] == this_month and month(text="x")["this_month"] is True
    assert choose("x").status_code == 422


def test_basic_rule_and_own_order_of_the_sources():
    from health.series import per_day

    rows = [
        {"concept_id": "c", "day": date(2026, 11, 1), "value": v, "source": s, "provenance": p}
        for v, s, p in ((1, "watch", "wearable"), (2, "app", "app"), (3, "zwatch", "wearable"))
    ]
    assert per_day(rows)["c"][date(2026, 11, 1)] == (1, "watch")  # basic rule, then the name
    assert per_day(rows, prefer={"c": ["zwatch"]})["c"][date(2026, 11, 1)] == (3, "zwatch")  # two of a kind
    assert per_day(rows, prefer={"c": ["app", "watch"]})["c"][date(2026, 11, 1)] == (2, "app")  # even against it


def test_own_order_of_the_sources(alice, bob):

    from health.models import SourcePriority

    add(alice, "garmin", "activities", recent(GARMIN_ACTIVITY), key="a1")
    add(alice, "hevy", "workouts", recent(HEVY_WORKOUT), key="h")  # the same training from the app: 60 minutes
    translate(alice)
    client = lab_client()

    def duration():
        return value_tile(client, "kindly:training.duration")["chart"]["series"][0][1]

    garmin_minutes = duration()
    assert '"frame": "source_order"' in client.get(reverse("health:source_order")).content.decode()  # the app's page

    def training():
        areas = client.get("/api/v1/health/source-order").json()["areas"]
        return next(a for a in areas if a["key"] == "training")

    first = training()
    assert first["name"] == "Training" and [s["key"] for s in first["sources"]] == ["garmin", "hevy"]
    assert first["own"] is False and first["against"] == []  # the basic rule
    moved = move_source(client, "training", "up", "hevy").json()
    assert moved["saved"] is True and "neu berechnet" in moved["said"][0]["text"]
    assert duration() == 60.0 != garmin_minutes
    now = training()
    assert [s["key"] for s in now["sources"]] == ["hevy", "garmin"] and now["own"] is True
    assert len(now["against"]) == 1 and now["against"][0]["first"].startswith("Hevy")  # an app before a watch: said
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        assert SourcePriority.objects.get().order == {"training": ["hevy", "garmin"]}
        from analysis.models import AnalysisSchedule

        assert AnalysisSchedule.objects.get().due_at <= timezone.now() + timedelta(minutes=16)  # computed again soon
    with db_role("kindly_owner"), subject_context(bob.subject_id):
        assert not SourcePriority.objects.exists()
    move_source(client, "training", "reset")
    assert duration() == garmin_minutes and training()["own"] is False
    assert move_source(client, "nonsense", "reset").status_code == 404
    assert move_source(client, "training", "sideways").status_code == 422


def test_main_sleep_follows_the_own_order():
    from datetime import UTC

    from analysis.features import main_sleep

    night = {"kind_id": "kindly:episode.sleep", "day": date(2026, 11, 2), "tz": "Europe/Berlin"}
    watch = {
        **night,
        "source": "watch",
        "provenance": "wearable",
        "start": datetime(2026, 11, 1, 22, tzinfo=UTC),
        "end": datetime(2026, 11, 2, 6, tzinfo=UTC),
    }
    ring = {
        **night,
        "source": "ring",
        "provenance": "wearable",
        "start": datetime(2026, 11, 1, 23, tzinfo=UTC),
        "end": datetime(2026, 11, 2, 6, tzinfo=UTC),
    }
    assert main_sleep([watch, ring])[date(2026, 11, 2)]["source"] == "watch"  # the longer one
    preferred = [{**watch, "prefer": 1}, {**ring, "prefer": 0}]
    assert main_sleep(preferred)[date(2026, 11, 2)]["source"] == "ring"


def test_nights_page_mentions_the_cpap_only_with_one(alice):
    add(alice, "garmin", "sleep", GARMIN_SLEEP, key="s")
    translate(alice)
    found = lab_client().get("/api/v1/health/nights").json()
    assert found["has_cpap"] is False and found["total"] == 1  # the app then writes the text without the CPAP


def test_chart_axes_are_kept_in_the_account(alice, bob):
    """ADR-0120: the axis a person sets holds on every device; only clean values are kept; nobody else sees it."""
    import json

    from health.models import ChartAxes

    client = lab_client()
    url = reverse("health:axes")
    answer = client.post(
        url,
        json.dumps(
            {
                "axes": {
                    "obs:loinc:93832-4": {"low": 5, "high": 9.5, "div": "finer"},
                    "obs:x": {"low": "drop table", "div": "huge"},
                }
            }
        ),
        content_type="application/json",
    )
    assert answer.status_code == 200
    assert answer.json()["axes"] == {"obs:loinc:93832-4": {"low": 5.0, "high": 9.5, "div": "finer"}}
    # the page brings the axes along
    page = client.get(reverse("analysis:explore")).content.decode()
    assert 'id="axis-setup"' in page and '"div": "finer"' in page
    with subject_context(bob.subject_id):
        assert not ChartAxes.objects.exists()  # row-level security: only one's own
    # an empty setting means automatic again
    client.post(url, json.dumps({"axes": {"obs:loinc:93832-4": {}}}), content_type="application/json")
    with subject_context(alice.subject_id):
        assert ChartAxes.objects.get(subject_id=alice.subject_id).axes == {}
    assert client.post(url, "nonsense", content_type="application/json").status_code == 400
    assert client.post(url, json.dumps({"axes": {"": {"low": 1}}}), content_type="application/json").status_code == 400


def test_a_laboratory_value_is_deleted_over_the_api_only_by_its_owner(alice, bob):
    client = lab_client()
    client.post(
        reverse("health:lab_new") + "?concept=loinc:4548-4",
        {"value": "5,6", "unit": "%", "sampled_on": "2026-11-20"},
    )
    rows = client.get("/api/v1/health/lab").json()["rows"]
    assert len(rows) == 1 and rows[0]["day"] == "2026-11-20" and rows[0]["history"].endswith("loinc:4548-4/")
    other = Client()
    login(other, "bob@example.com")
    assert other.get("/api/v1/health/lab").json()["rows"] == []
    assert other.delete(f"/api/v1/health/lab/{rows[0]['id']}").status_code == 404
    gone = client.delete(f"/api/v1/health/lab/{rows[0]['id']}").json()
    assert gone["saved"] is True and gone["said"][0]["text"] == "Der Wert ist gelöscht."
    assert client.get("/api/v1/health/lab").json()["rows"] == []
    with subject_context(alice.subject_id):
        assert not Observation.objects.exists()  # its observation went with it


def test_a_laboratory_value_is_entered_and_changed_over_the_api(alice, bob):
    client = lab_client()
    for name, args in (("health:lab_new", []), ("health:lab", [])):
        assert '"frame": "lab"' in client.get(reverse(name, args=args)).content.decode()  # one frame: no page load
    choices = client.get("/api/v1/health/lab-choices").json()["groups"]
    assert choices[0]["name"] == "Blutzucker" and "loinc:4548-4" in [c["code"] for c in choices[0]["concepts"]]
    form = client.get("/api/v1/health/lab-form?concept=loinc:2093-3").json()  # total cholesterol: two units
    assert form["changing"] is False and len(form["units"]) >= 2 and form["stored_as"]
    assert form["values"]["sampled_on"] == timezone.localdate().isoformat() and form["values"]["value"] == ""
    assert client.get("/api/v1/health/lab-form?concept=loinc:40443-4").status_code == 404  # no laboratory value
    assert client.get("/api/v1/health/lab-form").status_code == 404

    def save(body, concept="loinc:2093-3"):
        return client.post(f"/api/v1/health/lab?concept={concept}", body, content_type="application/json")

    wrong = save(
        {"value": "212", "unit": "mg/dL", "sampled_on": "2999-01-01", "reference_low": "9", "reference_high": "5"}
    )
    errors = wrong.json()["errors"]
    assert wrong.json()["saved"] is False and "sampled_on" in errors and "reference_high" in errors
    assert save({"value": "viel", "unit": "mg/dL", "sampled_on": "2026-11-20"}).json()["errors"]["value"]
    assert client.get("/api/v1/health/lab").json()["rows"] == []
    stored = save({"value": "212", "unit": "mg/dL", "sampled_on": "2026-11-20", "reference_high": "200"}).json()
    assert stored["saved"] is True and stored["errors"] == {} and stored["said"][0]["level"] == "success"
    row = client.get("/api/v1/health/lab").json()["rows"][0]
    assert row["entered"] == "212 mg/dL" and row["flag"] == "high"
    # changing: the form starts with what was entered; the change is a new record in place of the old one
    assert '"frame": "lab"' in client.get(reverse("health:lab_edit", args=[row["id"]])).content.decode()
    form = client.get(f"/api/v1/health/lab-form?record={row['id']}").json()
    assert form["changing"] is True and form["values"]["value"] == "212" and form["values"]["reference_high"] == "200"
    changed = client.put(
        f"/api/v1/health/lab/{row['id']}",
        {**form["values"], "value": "190"},
        content_type="application/json",
    ).json()
    assert changed["saved"] is True
    rows = client.get("/api/v1/health/lab").json()["rows"]
    assert len(rows) == 1 and rows[0]["entered"] == "190 mg/dL" and rows[0]["flag"] == "" and rows[0]["id"] != row["id"]
    # nobody else's values
    other = Client()
    login(other, "bob@example.com")
    assert other.get(f"/api/v1/health/lab-form?record={rows[0]['id']}").status_code == 404
    assert (
        other.put(f"/api/v1/health/lab/{rows[0]['id']}", form["values"], content_type="application/json").status_code
        == 404
    )
    assert other.get(reverse("health:lab_edit", args=[rows[0]["id"]])).status_code == 404


def test_a_value_not_in_the_catalogue_is_entered_once_with_a_comment(alice):
    """request, 2026-12-17: laboratory values that are not in the catalogue, entered once with a name and unit of their
    own, and a comment to every value (e.g. the laboratory's note on the range). All values synthetic."""
    client = lab_client()

    def send(body, path="/api/v1/health/lab?concept=own"):
        return client.post(path, body, content_type="application/json").json()

    assert client.get("/api/v1/health/lab-form?concept=own").json()["own"] is True
    missing = send({"value": "5", "unit": "pmol/L", "sampled_on": "2026-11-20"})
    assert not missing["saved"] and "name" in missing["errors"]
    saved = send(
        {
            "name": "Synthetic  index",
            "value": "40,5",
            "unit": "pmol/L",
            "sampled_on": "2026-11-20",
            "reference_low": "50",
            "reference_high": "90",
            "note": "Synthetic note on the range.",
        }
    )
    assert saved["saved"], saved
    [row] = client.get("/api/v1/health/lab").json()["rows"]
    assert row["name"] == "Synthetic index" and row["entered"] == "40,5 pmol/L" and row["flag"] == "low"
    assert (
        row["reference"] == "50 – 90 pmol/L" and row["history"] == "" and row["note"] == "Synthetic note on the range."
    )
    with subject_context(alice.subject_id):
        assert not Observation.objects.exists()  # kept as entered, no history of its own
    form = client.get(f"/api/v1/health/lab-form?record={row['id']}").json()
    assert form["own"] and form["values"]["name"] == "Synthetic index" and form["values"]["note"]
    changed = client.put(
        f"/api/v1/health/lab/{row['id']}",
        {**form["values"], "note": "Synthetic second note."},
        content_type="application/json",
    ).json()
    assert changed["saved"]
    assert client.get("/api/v1/health/lab").json()["rows"][0]["note"] == "Synthetic second note."
    # a catalogue value takes a comment too
    send(
        {"value": "20", "unit": "umol/L", "sampled_on": "2026-11-21", "note": "Synthetic fasting."},
        "/api/v1/health/lab?concept=loinc:2498-4",
    )
    assert client.get("/api/v1/health/lab").json()["rows"][0]["note"] == "Synthetic fasting."
