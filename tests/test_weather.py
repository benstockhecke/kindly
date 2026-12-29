"""
Weather and daylight (ADR-0094) against a synthetic Open-Meteo (httpx.MockTransport).
"""

from datetime import date, timedelta

import httpx
import pytest
from django.urls import reverse
from django.utils import timezone

from core.rls import subject_context
from sources import crypto, registry
from sources.models import SourceConnection, SourceCredential
from sources.weather.adapter import WeatherAdapter
from test_sharing import signed_in
from test_sync import records, work

pytestmark = pytest.mark.django_db


class Server:
    def __init__(self):
        self.requests = []

    def handle(self, request):
        self.requests.append(request)
        if request.url.host == "geocoding-api.open-meteo.com":
            if request.url.params["name"] in ("Nirgendwo", "Hamburg-Synthviertel"):
                return httpx.Response(200, json={"generationtime_ms": 0.1})
            return httpx.Response(
                200, json={"results": [{"name": "Hamburg", "latitude": 53.55073, "longitude": 9.99302}]}
            )
        if "forecast_days" in request.url.params:  # the forecast for the weather widget (ADR-0173)
            days = [timezone.localdate() + timedelta(days=i) for i in range(int(request.url.params["forecast_days"]))]
            n = len(days)
            return httpx.Response(
                200,
                json={
                    "daily": {
                        "time": [d.isoformat() for d in days],
                        "weather_code": [2, 61, 0, 3, 95, 71, 45][:n],
                        "temperature_2m_max": [6.4] * n,
                        "temperature_2m_min": [-0.6] * n,
                        "precipitation_sum": [0.0, 3.2, 0.0, 0.1, 8.0, 2.0, 0.0][:n],
                        "precipitation_probability_max": [10, 80, 0, 20, 90, 60, 5][:n],
                        "wind_speed_10m_max": [18.0] * n,
                        "uv_index_max": [1.2] * n,
                        "sunshine_duration": [10800.0] * n,
                        "daylight_duration": [28800.0] * n,
                        "sunrise": [f"{d}T08:24" for d in days],
                        "sunset": [f"{d}T16:02" for d in days],
                    }
                },
            )
        first = date.fromisoformat(request.url.params["start_date"])
        last = date.fromisoformat(request.url.params["end_date"])
        days = [(first + timedelta(days=i)) for i in range((last - first).days + 1)]
        n = len(days)
        return httpx.Response(
            200,
            json={
                "daily": {
                    "time": [d.isoformat() for d in days],
                    "temperature_2m_max": [5.0] * n,
                    "temperature_2m_min": [-1.0] * n,
                    "temperature_2m_mean": [2.0] * n,
                    "precipitation_sum": [0.4] * n,
                    "sunshine_duration": [7200.0] * n,
                    "daylight_duration": [28800.0] * n,
                    "sunrise": [f"{d}T08:24" for d in days],
                    "sunset": [f"{d}T16:00" for d in days],
                    "uv_index_max": [None] * n,
                    "shortwave_radiation_sum": [2.5] * n,
                    "cloud_cover_mean": [80] * n,
                    "pressure_msl_mean": [1000 + 3 * i for i in range(n)],
                    "relative_humidity_2m_mean": [90] * n,
                    "wind_speed_10m_max": [20.0] * n,
                }
            },
        )


@pytest.fixture
def weather():
    server = Server()
    adapter = WeatherAdapter(transport=httpx.MockTransport(server.handle), sleep=lambda s: None)
    adapter.server = server
    original = registry.get("weather")
    registry.register(adapter)
    yield adapter
    registry.register(original)


def test_weather_by_day_with_a_coarse_place_only(weather, make_user):
    from health.models import Observation

    kim = make_user("kim@example.com")
    with subject_context(kim.subject_id):
        conn = SourceConnection.objects.create(subject_id=kim.subject_id, source="weather", initial_depth_days=30)
        key_id, ciphertext = crypto.encrypt({"place": "Hamburg"}, subject_id=kim.subject_id, connection_id=conn.pk)
        SourceCredential.objects.create(
            subject_id=kim.subject_id, connection=conn, key_id=key_id, ciphertext=ciphertext
        )
    work()
    with subject_context(kim.subject_id):
        assert SourceConnection.objects.get().external_account_id == "53.6,10.0"
    sent = [r for r in weather.server.requests if r.url.host != "geocoding-api.open-meteo.com"]
    assert sent and all(r.url.params["latitude"] == "53.6" and r.url.params["longitude"] == "10.0" for r in sent)
    stored = records(kim, "daily")
    today = timezone.localdate().isoformat()
    assert today in stored
    day = stored[today].payload
    assert day["sunshine_h"] == 2.0 and day["sunrise"] == 8.4 and day["pressure_change"] == 3.0
    with subject_context(kim.subject_id):
        codes = set(
            Observation.objects.filter(concept__code__startswith="kindly:weather.").values_list("concept_id", flat=True)
        )
    assert {"kindly:weather.daylight", "kindly:weather.pressure_change", "kindly:weather.radiation"} <= codes
    assert "kindly:weather.uv" not in codes  # the archive has no UV: nothing made up


def test_an_unknown_place_is_refused(weather):
    from sources.adapters import AuthError

    with pytest.raises(AuthError):
        weather.verify({"place": "Nirgendwo"})


def test_a_district_the_service_does_not_know_falls_back_to_its_town(weather):
    """A district ("Musterstadt-Nord") was not found; the town before the hyphen is."""
    assert weather.place({"place": "Hamburg-Synthviertel"})[:2] == (53.6, 10.0)
    asked = [r.url.params["name"] for r in weather.server.requests if r.url.host == "geocoding-api.open-meteo.com"]
    assert asked == ["Hamburg-Synthviertel", "Hamburg"]


def _with_weather(make_user):
    kim = make_user("kim@example.com")
    with subject_context(kim.subject_id):
        conn = SourceConnection.objects.create(subject_id=kim.subject_id, source="weather", initial_depth_days=3)
        key_id, ciphertext = crypto.encrypt({"place": "Hamburg"}, subject_id=kim.subject_id, connection_id=conn.pk)
        SourceCredential.objects.create(
            subject_id=kim.subject_id, connection=conn, key_id=key_id, ciphertext=ciphertext
        )
    work()
    return kim


def _widget(client, kind):
    client.post(reverse("home:add"), {"type": kind})
    return next(w for w in client.get("/api/v1/home/start").json()["widgets"] if w["type"] == kind)


def test_the_weather_widget_shows_the_forecast_as_chosen(weather, make_user):
    """request, 2026-12-13: "ein konfigurierbares Wetter-Widget" (ADR-0173)."""
    from health.models import Observation

    kim = _with_weather(make_user)
    forecast = records(kim, "forecast")
    assert len(forecast) == 7
    today = timezone.localdate()
    assert forecast[f"forecast:{today}"].payload["rain_chance"] == 10
    with subject_context(kim.subject_id):  # a forecast is no measurement
        assert not Observation.objects.filter(raw_record__data_type="forecast").exists()

    client = signed_in("kim@example.com")
    widget = _widget(client, "weather")
    assert widget["settings"] == {"days": 3, "show": ["rain", "uv"]}
    body = widget["body"]
    assert body["connected"] and body["show"] == ["rain", "uv"]
    assert [d["sky"] for d in body["days"]] == ["Teils bewölkt", "Leichter Regen", "Klar"]
    first = body["days"][0]
    assert first["icon"] == "cloud-sun" and first["high"] == 6 and first["low"] == -1 and first["sunrise"] == "08:24"

    answer = client.put(
        f"/api/v1/home/widgets/{widget['id']}/settings",
        {"settings": {"days": 7, "show": ["wind", "nonsense"]}},
        content_type="application/json",
    )
    assert answer.status_code == 200
    body = next(w for w in client.get("/api/v1/home/start").json()["widgets"] if w["type"] == "weather")["body"]
    assert len(body["days"]) == 7 and body["show"] == ["wind"] and body["days"][4]["icon"] == "cloud-lightning"


def test_the_weather_widget_without_the_source_points_to_it(make_user):
    make_user("kim@example.com")
    body = _widget(signed_in("kim@example.com"), "weather")["body"]
    assert body == {
        "kind": "weather",
        "connected": False,
        "days": [],
        "show": ["rain", "uv"],
        "fetched": None,
        "href": reverse("sources:connect", args=["weather"]),
    }
