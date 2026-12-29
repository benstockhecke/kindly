"""
Kachelmannwetter (ADR-0094) against a synthetic API: measured station values
come before the model values of Open-Meteo.
"""

from datetime import timedelta

import httpx
import pytest
from django.utils import timezone

from core.rls import subject_context
from sources import crypto, registry
from sources.kachelmann.adapter import KachelmannAdapter
from sources.models import SourceConnection, SourceCredential
from sources.weather.adapter import WeatherAdapter
from test_sync import work
from test_weather import Server as OpenMeteo

pytestmark = pytest.mark.django_db
KEY = "synthetic-kachelmann-key"


class Station:
    def __init__(self):
        self.requests = []

    def handle(self, request):
        self.requests.append(request)
        assert request.headers["X-API-Key"] == KEY
        path = request.url.path.removeprefix("/v02")
        if path.startswith("/station/search/"):
            assert path == "/station/search/53.6/10.0"
            return httpx.Response(
                200,
                json=[
                    {"id": "far", "distance": 25.0, "recentlyActive": True},
                    {"id": "10147", "name": "Hamburg-Fuhlsbüttel", "distance": 4.2, "recentlyActive": True},
                ],
            )
        if path == "/station/10147/observations/1d":
            today = timezone.localdate()
            return httpx.Response(
                200,
                json={
                    "stationId": "10147",
                    "data": [
                        {
                            "dateTime": f"{today - timedelta(days=i)}T00:00:00+01:00",
                            "tempMean": 9.0,
                            "precSum": 1.5,
                            "pressureMslMean": 1010.0 + i,
                            "globalRadiationSum": 3000.0,
                            "windSpeedMax": 10.0,
                        }
                        for i in range(3)
                    ],
                },
            )
        return httpx.Response(404)


@pytest.fixture
def both():
    meteo, station = OpenMeteo(), Station()
    weather = WeatherAdapter(transport=httpx.MockTransport(meteo.handle), sleep=lambda s: None)
    kachelmann = KachelmannAdapter(transport=httpx.MockTransport(station.handle), sleep=lambda s: None)
    kachelmann.geocoder = lambda: weather
    originals = registry.get("weather"), registry.get("kachelmann")
    registry.register(weather)
    registry.register(kachelmann)
    yield kachelmann
    for original in originals:
        registry.register(original)


def connect(user, source, creds):
    with subject_context(user.subject_id):
        conn = SourceConnection.objects.create(subject_id=user.subject_id, source=source, initial_depth_days=7)
        key_id, ciphertext = crypto.encrypt(creds, subject_id=user.subject_id, connection_id=conn.pk)
        SourceCredential.objects.create(
            subject_id=user.subject_id, connection=conn, key_id=key_id, ciphertext=ciphertext
        )


def test_measured_station_values_come_first(both, make_user):
    from health.models import Concept, Observation
    from health.views import _daily

    kim = make_user("kim@example.com")
    connect(kim, "weather", {"place": "Hamburg"})
    connect(kim, "kachelmann", {"place": "Hamburg", "api_key": KEY})
    work()
    with subject_context(kim.subject_id):
        assert SourceConnection.objects.get(source="kachelmann").external_account_id == "station-10147"
        daily = _daily(kim.subject_id, Concept.objects.in_bulk(["kindly:weather.temp_mean", "kindly:weather.daylight"]))
        sources = {o.source for o in Observation.objects.filter(concept_id="kindly:weather.temp_mean")}
    today = timezone.localdate()
    assert sources == {"weather", "kachelmann"}
    assert daily["kindly:weather.temp_mean"][today] == (9.0, "kachelmann")  # measured before modelled
    assert daily["kindly:weather.daylight"][today][1] == "weather"  # only the model has daylight
    yesterday = today - timedelta(days=1)
    assert daily["kindly:weather.temp_mean"][yesterday][0] == 9.0


def test_the_place_may_be_the_coordinates_of_the_api_location_and_a_refusal_names_it():
    """Kachelmann answers only about 5 km around the API locations set there. The place may be those coordinates; a 403 names the place as a reason."""
    from sources.adapters import AuthError

    assert KachelmannAdapter.coordinates("52.521, 13.409") == (52.521, 13.409)
    assert KachelmannAdapter.coordinates(" 52.52119;13.40949 ") == (52.521, 13.409)
    assert KachelmannAdapter.coordinates("Berlin") is None and KachelmannAdapter.coordinates("10178") is None
    assert KachelmannAdapter.coordinates("95.0, 6.8") is None

    asked = []

    class Refusing(KachelmannAdapter):
        def request(self, credentials, method, path, params=None, **kw):
            asked.append((path, (params or {}).get("radius")))
            raise AuthError("the key was rejected by the source", detail="HTTP 403")

    with pytest.raises(AuthError) as refused:
        Refusing().verify({"api_key": KEY, "place": "52.521, 13.409"})
    # no lookup of a town, the point as given; refused wide, then once narrow
    assert asked == [("/station/search/52.521/13.409", 25), ("/station/search/52.521/13.409", 10)]
    assert "API locations" in str(refused.value) and refused.value.detail == "HTTP 403 coordinates"


def test_coordinates_are_read_as_people_write_them():
    """request, 2026-12-20: "Kachelmannwetter funktioniert nicht": a point not read as coordinates was looked up as a
    town and rounded to about 10 km, outside the 5 km the source allows around an API location."""
    read = KachelmannAdapter.coordinates
    assert read("52,521 13,409") == (52.521, 13.409)  # written the German way
    assert read("52,52119; 13,40949") == (52.521, 13.409)
    assert read("52.521° N, 13.409° E") == (52.521, 13.409)
    assert read("52.521N 13.409O") == (52.521, 13.409)
    assert read("33.9 S, 18.4 E") == (-33.9, 18.4) and read("40.7, 74.0 W") == (40.7, -74.0)
    assert read("https://www.google.com/maps/@52.5211,13.4094,15z") == (52.521, 13.409)
    assert read("https://www.openstreetmap.org/#map=16/52.5211/13.4094") == (52.521, 13.409)
    assert read("https://www.openstreetmap.org/?mlat=52.5211&mlon=13.4094") == (52.521, 13.409)
    assert read("10178 Berlin") is None and read("51") is None


def test_a_station_that_may_not_be_read_gives_way_to_the_next_and_a_town_is_named_as_the_reason():
    """Finding a station does not mean its values may be read (the source's documentation): the next nearest one
    is tried. A town refused says to enter the coordinates."""
    from sources.adapters import AuthError

    asked = []

    class Picky(KachelmannAdapter):
        def request(self, credentials, method, path, params=None, **kw):
            asked.append(path)
            if path.startswith("/station/search/"):
                return {"data": [{"id": "far", "distance": 9.0}, {"id": "near", "distance": 2.0}]}
            if path == "/station/far/observations/1d":
                return {"data": []}
            raise AuthError("the key was rejected by the source", detail="HTTP 403")

    assert Picky().verify({"api_key": KEY, "place": "52,521 13,409"}).external_id == "station-far"
    assert asked == ["/station/search/52.521/13.409", "/station/near/observations/1d", "/station/far/observations/1d"]

    class Nowhere(KachelmannAdapter):
        def request(self, credentials, method, path, params=None, **kw):
            raise AuthError("the key was rejected by the source", detail="HTTP 403")

    town = Nowhere()
    town.geocoder = lambda: type("G", (), {"place": lambda self, c: (52.5, 13.4, "Town")})()
    with pytest.raises(AuthError) as refused:
        town.verify({"api_key": KEY, "place": "Synthstadt"})
    assert refused.value.detail == "HTTP 403 town" and "coordinates of your API location" in str(refused.value)

    class WrongKey(KachelmannAdapter):
        def request(self, credentials, method, path, params=None, **kw):
            raise AuthError("the key was rejected by the source", detail="HTTP 401")

    with pytest.raises(AuthError) as wrong:
        WrongKey().verify({"api_key": "x", "place": "52.521, 13.409"})
    assert wrong.value.detail == "HTTP 401"  # a wrong key stays a wrong key


class Moved(Station):
    """The same key; the place moved to coordinates near another station."""

    def handle(self, request):
        path = request.url.path.removeprefix("/v02")
        if path.startswith("/station/search/"):
            self.requests.append(request)
            assert request.headers["X-API-Key"] == KEY and path == "/station/search/53.611/10.001"
            return httpx.Response(200, json=[{"id": "10150", "distance": 1.0, "recentlyActive": True}])
        if path == "/station/10150/observations/1d":
            self.requests.append(request)
            today = timezone.localdate()
            return httpx.Response(200, json={"data": [{"dateTime": f"{today}T00:00:00+01:00", "tempMean": 7.0}]})
        return super().handle(request)


def test_the_place_is_changed_on_its_own_and_the_key_stays(both, make_user, client):
    """request, 2026-12-21: "für kachelmannwetter benötige ich als Nutzer ebenfalls eine Möglichkeit den Ort … anzugeben".
    The place is changed without typing the key again, checked at once; a new station is no other account."""
    from conftest import login, source_question
    from test_sources_ui import reauthenticate

    kim = make_user("kim@example.com")
    connect(kim, "kachelmann", {"place": "Hamburg", "api_key": KEY})
    work()
    login(client, "kim@example.com")
    reauthenticate(client)
    labels = [a["label"] for a in client.get("/api/v1/sources/kachelmann").json()["actions"]]
    assert "Ort ändern" in labels and "Schlüssel ändern" in labels
    asked = source_question(client, "kachelmann", "place")
    assert 'name="place"' in asked["text"] and "nicht" in asked["page"]["intro"]  # the old place is not readable
    moved = Moved()
    both._client._transport = httpx.MockTransport(moved.handle)
    told = client.post(
        "/api/v1/sources/kachelmann/ask/place", {"values": {"place": "53.611, 10.001"}}, content_type="application/json"
    ).json()
    assert told["next"] == "/sources/kachelmann/"
    with subject_context(kim.subject_id):
        conn = SourceConnection.objects.get(source="kachelmann")
        assert conn.status == SourceConnection.Status.PENDING
        assert "53.611" not in str(conn.options)  # encrypted
    work(kim)
    with subject_context(kim.subject_id):
        conn = SourceConnection.objects.get(source="kachelmann")
        assert (conn.status, conn.external_account_id) == (SourceConnection.Status.ACTIVE, "station-10150")
    assert moved.requests  # asked with the key stored before
    assert "53.611, 10.001" in str(source_question(client, "kachelmann", "place")["page"]["form"])
    # a key stored anew with its own place: that place counts again
    stored = client.post(
        "/api/v1/sources/kachelmann/ask/connect",
        {"values": {"credential_api_key": KEY, "credential_place": "Hamburg", "initial_depth_days": "90"}},
        content_type="application/json",
    ).json()
    assert stored["next"] == "/sources/kachelmann/"
    with subject_context(kim.subject_id):
        assert "place" not in SourceConnection.objects.get(source="kachelmann").options


def test_the_weather_has_only_a_place_to_change(both, make_user, client):
    from conftest import login

    kim = make_user("kim@example.com")
    connect(kim, "weather", {"place": "Hamburg"})
    work()
    login(client, "kim@example.com")
    labels = [a["label"] for a in client.get("/api/v1/sources/weather").json()["actions"]]
    assert "Ort ändern" in labels and "Schlüssel ändern" not in labels
