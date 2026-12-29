"""
Kachelmannwetter (Meteologix AG) with the person's own API key (ADR-0094):
measured values of the nearest weather station. The API is part of the
Kachelmannwetter Plus subscription (hobby package); the key is made at
accounts.meteologix.com. Documentation: api.kachelmannwetter.com/v02/_doc.html

Measured station values come before Open-Meteo's model values for the same
day (provenance "app" ranks above "estimate", health/series.py), so they
count first when both are connected. Daily aggregates reach back 7 days; the
older days stay stored. The place is looked up like for the weather source
and only rounded coordinates are sent.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils.translation import gettext_lazy as _
from django.utils.translation import gettext_noop

from ..adapters import AccountInfo, AuthError, Capabilities, DataType, FetchRequest, InvalidResponse, Page, Record
from ..tasks import TaskService
from ..weather.adapter import WeatherAdapter

KNOT = 1.852  # km/h
# the place as coordinates, as at Kachelmann's API locations (request, 2026-12-17: "52.521, 13.409"; also written the
# German way ("52,521 13,409"), with degrees and N/E ("52.521° N, 13.409° E") or as a map link (request, 2026-12-20: still
# refused; a point not read as coordinates was looked up as a town and rounded to 10 km, outside the 5 km there)
NUMBER = r"(-?\d{1,3}(?:[.,]\d+)?)"
COORDINATES = re.compile(rf"^\s*{NUMBER}\s*°?\s*([NS])?\s*(?:[,;/]|\s)\s*{NUMBER}\s*°?\s*([EOW])?\s*$", re.IGNORECASE)
MAP_LINK = re.compile(r"(?:@|[?&](?:q|query|ll|mlat)=|#map=\d+/)(-?\d{1,2}\.\d+)(?:,|&mlon=|/)(-?\d{1,3}\.\d+)")
# km: the search radius. Tried with a Plus key: up to 25 km is answered, 29 km and more refused
# with 403 wherever the point lies; kindly asked for 30 km, so every search was refused. 10 km once more if a
# narrower limit ever applies.
RADII = (25, 10)
TRIES = 5  # stations tried, nearest first, until one may be read


class KachelmannAdapter(TaskService):
    source = "kachelmann"
    label = "Kachelmannwetter"
    summary = _("Weather station: measured values near you with your Kachelmannwetter Plus API key")
    version = "1"
    base_url = "https://api.kachelmannwetter.com/v02"
    credential_fields = {
        "api_key": _("Kachelmannwetter API key (accounts.meteologix.com, with the Plus subscription)"),
        "place": _(
            "The coordinates of your API location at Kachelmannwetter, e.g. 52.521, 13.409 or 52,521 13,409 (used "
            "to about 100 m; the source answers only about 5 km around it). A town or postcode works only by luck: "
            "it is used to about 10 km"
        ),
    }
    credential_plain = ("place",)
    rate_limit = (60, 60.0)
    data_types = {
        "station_daily": DataType(
            "station_daily",
            _("Measured weather of the day"),
            Capabilities(full_list=True),
            domains=("environment",),
            listed_back=timedelta(0),
            description=_(
                "Measured at the nearest station: temperature, rain, air pressure and "
                "its change, humidity, wind, global radiation."
            ),
        ),
    }

    geocoder = WeatherAdapter  # the place is looked up like for the weather source

    def auth_header(self, key: str) -> dict:
        return {"X-API-Key": key}

    @staticmethod
    def coordinates(place: str) -> tuple[float, float] | None:
        """The place given as coordinates: Kachelmann answers only within about 5 km of the API locations the
        person set there (request, 2026-12-17. Rounded to 0.001° (about
        100 m); south and west make a value negative."""
        text = str(place or "").strip()[:300]
        link = MAP_LINK.search(text)
        if link:
            lat, lon = float(link[1]), float(link[2])
        else:
            found = COORDINATES.match(text)
            if not found:
                return None
            lat, lon = _number(found[1]), _number(found[3])
            if lat is None or lon is None:
                return None
            if (found[2] or "").upper() == "S":
                lat = -abs(lat)
            if (found[4] or "").upper() == "W":
                lon = -abs(lon)
        return (round(lat, 3), round(lon, 3)) if -90 <= lat <= 90 and -180 <= lon <= 180 else None

    def _refused(self, given: bool) -> AuthError:
        """A known key, but not for this place: what the person can do, as it was asked (request, 2026-12-20."""
        if given:
            return AuthError(
                gettext_noop(
                    "the source refused these coordinates: they lie more than about 5 km from your API locations at "
                    "the source; enter the coordinates of one of them"
                ),
                detail="HTTP 403 coordinates",
            )
        return AuthError(
            gettext_noop(
                "the source refused the place: a town is used only to about 10 km, but the source answers only about "
                "5 km around your API locations; enter the coordinates of your API location, e.g. 52.521, 13.409"
            ),
            detail="HTTP 403 town",
        )

    def _candidates(self, credentials) -> tuple[list[dict], bool]:
        """(stations near the place, nearest first; whether the place was given as coordinates). A search wider than
        the source allows is refused (403): then once more, narrower."""
        given = self.coordinates(str(credentials.get("place", "")))
        lat, lon = given if given else self.geocoder().place(credentials)[:2]
        for radius in RADII:
            try:
                answer = self.request(credentials, "GET", f"/station/search/{lat}/{lon}", {"radius": radius})
            except AuthError as error:
                if getattr(error, "detail", "") == "HTTP 403":
                    continue  # known key, but not here (or not this wide)
                raise
            return self._ranked(answer.get("data")), bool(given)
        raise self._refused(bool(given))

    @staticmethod
    def _ranked(found) -> list[dict]:
        stations = [s for s in (found if isinstance(found, list) else []) if isinstance(s, dict) and s.get("id")]
        active = [s for s in stations if s.get("recentlyActive") is not False] or stations
        if not active:
            raise InvalidResponse(gettext_noop("no weather station near this place"))
        return sorted(active, key=lambda s: s.get("distance") if isinstance(s.get("distance"), (int, float)) else 1e9)

    def _observed(self, credentials) -> tuple[str, list]:
        """(the nearest station that may be read, its daily values). Finding a station does not mean its values
        may be read (the source's documentation): one refused, the next nearest is tried."""
        stations, given = self._candidates(credentials)
        for station in stations[:TRIES]:
            try:
                answer = self.request(credentials, "GET", f"/station/{station['id']}/observations/1d")
            except AuthError as error:
                if getattr(error, "detail", "") == "HTTP 403":
                    continue
                raise
            data = answer.get("data") or []
            return str(station["id"]), list(data.values()) if isinstance(data, dict) else data
        raise self._refused(given)

    def verify(self, credentials: dict) -> AccountInfo:
        station, _rows = self._observed(credentials)  # connected only once values can really be read
        return AccountInfo(external_id=f"station-{station}")

    def fetch(self, credentials: dict, request: FetchRequest) -> Page:
        if request.data_type != "station_daily":
            raise InvalidResponse(gettext_noop("this data type is no longer available"))
        station, rows = self._observed(credentials)
        return Page(records=day_records(rows), account_id=f"station-{station}")


def _number(text: str) -> float | None:
    """One coordinate, with a decimal point or a decimal comma ("52,521"): one mark is always the decimal one."""
    from core.numbers import parse_decimal

    return parse_decimal(text, language="de" if "," in text else "en")


def day_records(rows: list) -> list[Record]:
    local = ZoneInfo(settings.TIME_ZONE)
    days = []
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("dateTime"), str):
            continue
        try:
            moment = datetime.fromisoformat(row["dateTime"].replace("Z", "+00:00"))
        except ValueError:
            continue
        day = moment.astimezone(local).date() if moment.tzinfo else moment.date()
        days.append((day, row))
    days.sort(key=lambda d: d[0])
    found, before = [], None

    def num(row, key):
        v = row.get(key)
        return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None

    for day, row in days:
        pressure = num(row, "pressureMslMean")
        radiation = num(row, "globalRadiationSum")
        wind = num(row, "windSpeedMax")
        payload = {
            "date": day.isoformat(),
            "temp_max": num(row, "tempMax"),
            "temp_min": num(row, "tempMin"),
            "temp_mean": num(row, "tempMean"),
            "precipitation": num(row, "precSum"),
            "pressure": pressure,
            "pressure_change": round(pressure - before, 1) if pressure is not None and before is not None else None,
            "humidity": num(row, "humidityRelativeMean"),
            "radiation": round(radiation / 1000, 2) if radiation is not None else None,  # kJ/m² -> MJ/m²
            "wind_max": round(wind * KNOT, 1) if wind is not None else None,
        }
        before = pressure
        at = datetime.combine(day, datetime.min.time(), local).astimezone(UTC)
        found.append(Record(key=day.isoformat(), payload=payload, occurred_at=at, occurred_tz=str(local)))
    return found
