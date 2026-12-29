"""
Polar (ADR-0097) against a synthetic AccessLink: the consent round trip, the
one-time code exchanged by the worker only, registration, the data types and
what they mean in the common model. All data synthetic.
"""

import base64
import json
from datetime import timedelta
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from conftest import db_role
from core.rls import subject_context
from sources import registry
from sources.models import RawRecord, SourceConnection, SourceCredential
from sources.polar.adapter import PolarAdapter
from test_sources_ui import reauthenticate
from test_sync import work

pytestmark = pytest.mark.django_db
CLIENT, SECRET = "synthetic-polar-client", "synthetic-polar-secret"
TOKEN, USER = "synthetic-polar-token", 4711


class AccessLink:
    def __init__(self, registered=False):
        self.requests, self.codes, self.registered = [], [], registered
        self.today = timezone.localdate()

    def handle(self, request):
        self.requests.append(request)
        if request.url.host == "polarremote.com":
            assert (
                request.headers["Authorization"] == "Basic " + base64.b64encode(f"{CLIENT}:{SECRET}".encode()).decode()
            )
            form = parse_qs(request.content.decode())
            self.codes.append(form["code"][0])
            if form["code"][0] != "synthetic-code" or len(self.codes) > 1:
                return httpx.Response(400, json={"error": "invalid_grant"})
            return httpx.Response(
                200, json={"access_token": TOKEN, "token_type": "bearer", "expires_in": 31535999, "x_user_id": USER}
            )
        assert request.headers["Authorization"] == f"Bearer {TOKEN}"
        path, day = request.url.path, self.today
        if path == "/v3/users" and request.method == "POST":
            assert json.loads(request.content) == {"member-id": f"kindly-{USER}"}
            if self.registered:
                return httpx.Response(409)
            self.registered = True
            return httpx.Response(200, json={"polar-user-id": USER})
        if not self.registered:
            return httpx.Response(403)
        if path == "/v3/users/sleep":
            return httpx.Response(
                200,
                json={
                    "nights": [
                        {
                            "date": str(day),
                            "sleep_start_time": f"{day - timedelta(days=1)}T23:10:00+01:00",
                            "sleep_end_time": f"{day}T07:00:00+01:00",
                            "light_sleep": 14400,
                            "deep_sleep": 5400,
                            "rem_sleep": 5400,
                            "total_interruption_duration": 1800,
                            "sleep_score": 81,
                            "sleep_charge": 4,
                            "continuity": 3.8,
                            "sleep_cycles": 5,
                            "hypnogram": {"23:10": 2},
                        }
                    ]
                },
            )
        if path == "/v3/users/nightly-recharge":
            return httpx.Response(
                200,
                json={
                    "recharges": [
                        {
                            "date": str(day),
                            "heart_rate_avg": 52,
                            "beat_to_beat_avg": 1150,
                            "heart_rate_variability_avg": 48,
                            "breathing_rate_avg": 14.2,
                            "nightly_recharge_status": 5,
                            "ans_charge": 3.4,
                        }
                    ]
                },
            )
        if path == "/v3/exercises":
            return httpx.Response(
                200,
                json=[
                    {
                        "id": "AbC123",
                        "start_time": f"{day}T17:30:00",
                        "start_time_utc_offset": 60,
                        "duration": "PT45M",
                        "calories": 420,
                        "distance": 8000.0,
                        "heart_rate": {"average": 142, "maximum": 171},
                        "sport": "RUNNING",
                        "training_load_pro": {"cardio-load": 88.5},
                        "heart_rate_zones": [{"index": 2, "in-zone": "PT20M"}, {"index": 3, "in-zone": "PT15M"}],
                        "route": [{"latitude": 53.5, "longitude": 10.0}],
                    }
                ],
            )
        if path == "/v3/users/physical-info":
            return httpx.Response(200, json={"weight": 72.5, "vo2_max": 48, "modified": f"{day}T08:00:00Z"})
        if path == "/v3/users/activities":
            params = request.url.params
            first, last = params["from"], params["to"]
            assert (timezone.datetime.fromisoformat(last) - timezone.datetime.fromisoformat(first)).days <= 27
            if first <= str(day) <= last:
                return httpx.Response(
                    200,
                    json=[
                        {
                            "start_time": f"{day}T00:00:00",
                            "steps": 9876,
                            "calories": 2400,
                            "active_calories": 600,
                            "distance_from_steps": 7250.0,
                            "active_duration": "PT1H30M",
                        }
                    ],
                )
            return httpx.Response(200, json=[])
        if path == "/v3/users/cardio-load/date":
            return httpx.Response(
                200,
                json=[
                    {
                        "date": str(day),
                        "cardio_load_status": "LOAD_STATUS_OK",
                        "cardio_load": 88.5,
                        "strain": 60.1,
                        "tolerance": 55.0,
                        "cardio_load_ratio": 1.09,
                    },
                    {"date": str(day - timedelta(days=1)), "cardio_load_status": "LOAD_STATUS_NOT_AVAILABLE"},
                ],
            )
        return httpx.Response(404)


@pytest.fixture
def polar():
    server = AccessLink()
    adapter = PolarAdapter(transport=httpx.MockTransport(server.handle), sleep=lambda s: None)
    original = registry.get("polar")
    registry.register(adapter)
    with override_settings(KINDLY_POLAR_CLIENT_ID=CLIENT, KINDLY_POLAR_CLIENT_SECRET=SECRET):
        yield server
    registry.register(original)


@pytest.fixture
def ben(client, make_user):
    from conftest import login

    user = make_user("ben@example.com")
    login(client, "ben@example.com")
    reauthenticate(client)
    return user


def consent(client, depth="90"):
    """Start on kindly's page; returns the state Polar would send back."""
    response = client.post(reverse("sources:connect", args=["polar"]), {"initial_depth_days": depth})
    assert response.status_code == 302
    target = urlparse(response.url)
    assert f"{target.scheme}://{target.netloc}{target.path}" == "https://flow.polar.com/oauth2/authorization"
    query = parse_qs(target.query)
    assert query["client_id"] == [CLIENT] and query["scope"] == ["accesslink.read_all"]
    assert query["redirect_uri"][0].endswith(reverse("sources:oauth_return", args=["polar"]))
    return query["state"][0]


def test_consent_round_trip_and_import(client, ben, polar):
    state = consent(client)
    response = client.get(reverse("sources:oauth_return", args=["polar"]), {"code": "synthetic-code", "state": state})
    assert response.status_code == 302
    with subject_context(ben.subject_id):
        conn = SourceConnection.objects.get(source="polar")
        assert (conn.status, conn.initial_depth_days) == ("pending", 90)
    assert polar.requests == []  # the web process never talks to Polar

    work()
    with subject_context(ben.subject_id), db_role("kindly_worker"):
        conn = SourceConnection.objects.get(source="polar")
        from sources.crypto import account_hmac

        assert (conn.status, conn.external_account_id) == (
            "active",
            account_hmac("polar", str(USER)),
        )  # a keyed hash, never the id itself (DA-24)
        cred = SourceCredential.objects.get(connection=conn)
        assert b"synthetic-code" not in bytes(cred.ciphertext) and TOKEN.encode() not in bytes(cred.ciphertext)
        kinds = set(RawRecord.objects.filter(source="polar").values_list("data_type", flat=True))
        exercise = RawRecord.objects.get(source="polar", data_type="exercises")
    assert kinds == {"sleep", "nightly_recharge", "exercises", "physical_info", "activities", "cardio_load"}
    assert "route" not in exercise.payload  # no GPS track is kept
    assert polar.codes == ["synthetic-code"]  # exchanged exactly once

    work(ben)  # the next run uses the stored token, no code any more
    assert polar.codes == ["synthetic-code"]


def test_values_in_the_common_model(client, ben, polar):
    from health.models import Episode, Observation

    state = consent(client)
    client.get(reverse("sources:oauth_return", args=["polar"]), {"code": "synthetic-code", "state": state})
    work()
    today = timezone.localdate()
    with subject_context(ben.subject_id):
        values = {o.concept_id: o.value for o in Observation.objects.filter(source="polar")}
        trainings = list(Episode.objects.filter(source="polar", kind_id="kindly:episode.training"))
    assert values["loinc:93832-4"] == pytest.approx(7.0)  # light + deep + REM, without the interruptions
    assert values["kindly:sleep.awake"] == 30 and values["kindly:polar.sleep_score"] == 81
    assert values["kindly:hrv.night_rmssd"] == 48 and values["kindly:polar.recharge_status"] == 5
    assert values["loinc:41950-7"] == 9876 and values["kindly:activity.distance"] == pytest.approx(7.25)
    assert values["kindly:activity.active_minutes"] == 90
    assert values["kindly:polar.cardio_load"] == 88.5 and values["kindly:polar.load_ratio"] == 1.09
    assert values["kindly:training.duration"] == 45 and values["kindly:training.distance"] == 8
    assert values["kindly:training.hr_zone3"] == 20 and values["kindly:training.hr_zone4"] == 15
    assert values["kindly:polar.training_load"] == 88.5
    assert values["loinc:29463-7"] == 72.5 and values["kindly:vo2max"] == 48
    assert len(trainings) == 1 and trainings[0].detail["activity"] == "running"
    assert trainings[0].start.isoformat().startswith(f"{today}T16:30:00")  # 17:30 at UTC+1


def test_wrong_state_or_declined_consent_store_nothing(client, ben, polar):
    consent(client)
    client.get(reverse("sources:oauth_return", args=["polar"]), {"code": "synthetic-code", "state": "forged"})
    state = consent(client)
    client.get(reverse("sources:oauth_return", args=["polar"]), {"error": "access_denied", "state": state})
    # a state is valid once
    client.get(reverse("sources:oauth_return", args=["polar"]), {"code": "synthetic-code", "state": state})
    with subject_context(ben.subject_id):
        assert not SourceConnection.objects.filter(source="polar").exists()


def test_a_spent_code_is_never_sent_again(client, ben, polar):
    polar.codes.append("used elsewhere")  # Polar refuses the exchange
    state = consent(client)
    client.get(reverse("sources:oauth_return", args=["polar"]), {"code": "synthetic-code", "state": state})
    work()
    work()
    with subject_context(ben.subject_id):
        conn = SourceConnection.objects.get(source="polar")
    assert conn.status == "needs_attention"
    assert polar.codes.count("synthetic-code") == 1


def test_failed_registration_is_repeated_before_fetching(client, ben, polar, monkeypatch):
    adapter = registry.get("polar")
    calls = []

    def flaky(credentials):
        calls.append(1)
        if len(calls) == 1:
            from sources.adapters import TransientError

            raise TransientError("synthetic")
        return PolarAdapter.register(adapter, credentials)

    monkeypatch.setattr(adapter, "register", flaky)
    state = consent(client)
    client.get(reverse("sources:oauth_return", args=["polar"]), {"code": "synthetic-code", "state": state})
    work()
    with subject_context(ben.subject_id):
        assert SourceConnection.objects.get(source="polar").status == "active"
        assert RawRecord.objects.filter(source="polar", data_type="sleep").exists()
    assert len(calls) == 2 and polar.codes == ["synthetic-code"]  # once it worked, never again (IMP-09)
    with db_role("kindly_worker"), subject_context(ben.subject_id):
        from sources.models import SyncState

        SyncState.objects.update(next_run_at=timezone.now())
    work()
    assert len(calls) == 2


def test_consent_page_is_allowed_as_form_target(client, ben, polar):
    response = client.get(reverse("sources:connect", args=["polar"]))
    assert response.status_code == 200
    assert "https://flow.polar.com" in response["Content-Security-Policy"]
    from conftest import source_question

    page = source_question(client, "polar", "connect")["text"]
    assert 'name="credential_' not in page  # no key to type in
