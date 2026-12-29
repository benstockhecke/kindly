"""
Weather and daylight at the person's place (ADR-0094), from Open-Meteo
(open-meteo.com; data CC BY 4.0, no key). Per day: temperature, rain,
sunshine and daylight, sunrise and sunset, UV, solar radiation (how much
light), cloud cover, air pressure and its change from the day before
(weather changes), humidity, wind.

The place is entered as a town or postcode and looked up with Open-Meteo's
geocoding; only coordinates rounded to 0.1° (about 10 km) are ever sent, never
anything about the person. Recent days come from the forecast service (they
are corrected for a few days, hence the overlap), older ones from the
archive (ERA5 reanalysis), which has no UV index.
"""

from __future__ import annotations

import re
import time
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import httpx
from django.conf import settings
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.utils.translation import gettext_noop

from core import net

from ..adapters import (
    AccountInfo,
    Adapter,
    AuthError,
    Capabilities,
    DataType,
    FetchRequest,
    InvalidResponse,
    Page,
    RateLimited,
    Record,
    TransientError,
)

GEOCODE = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST = "https://api.open-meteo.com/v1/forecast"
ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
RECENT_DAYS = 80  # the forecast service reaches this far back; older days from the archive
DAILY = (
    "temperature_2m_max",
    "temperature_2m_min",
    "temperature_2m_mean",
    "precipitation_sum",
    "sunshine_duration",
    "daylight_duration",
    "sunrise",
    "sunset",
    "uv_index_max",
    "shortwave_radiation_sum",
    "cloud_cover_mean",
    "pressure_msl_mean",
    "relative_humidity_2m_mean",
    "wind_speed_10m_max",
)
# The forecast for the weather widget (ADR-0173): the next days, kept as they are (no values in the common model:
# a forecast is no measurement); each fetch replaces the days it lists.
FORECAST_DAYS = 7
FORECAST_DAILY = (
    "weather_code",
    "temperature_2m_max",
    "temperature_2m_min",
    "precipitation_sum",
    "precipitation_probability_max",
    "wind_speed_10m_max",
    "uv_index_max",
    "sunshine_duration",
    "daylight_duration",
    "sunrise",
    "sunset",
)
TIMEOUT = httpx.Timeout(20.0)


class WeatherAdapter(Adapter):
    source = "weather"
    label = _("Weather and daylight")
    summary = _("Weather, daylight, UV and air pressure at your place (Open-Meteo, no account)")
    version = "1"
    credential_fields = {"place": _("Your town or postcode (only a point rounded to about 10 km is used)")}
    credential_plain = ("place",)
    rate_limit = (500, 60.0)
    data_types = {
        "daily": DataType(
            "daily",
            _("Weather of the day"),
            Capabilities(time_window=timedelta(days=31)),
            domains=("environment",),
            overlap=timedelta(days=4),
            description=_(
                "Per day: temperature, rain, sunshine and daylight, sunrise and sunset, UV, "
                "light (solar radiation), clouds, air pressure and its change, humidity, wind. "
                "Data: Open-Meteo.com, licence CC BY 4.0."
            ),
        ),
        "forecast": DataType(
            "forecast",
            _("Weather forecast"),
            Capabilities(full_list=True),
            domains=("environment",),
            listed_back=timedelta(0),
            description=_(
                "The next seven days for the weather widget: sky, temperature, rain and its probability, wind, UV, "
                "sunshine, sunrise and sunset. Only shown, never counted as a measured value. Data: Open-Meteo.com, "
                "licence CC BY 4.0."
            ),
        ),
    }

    def __init__(self, transport: httpx.BaseTransport | None = None, sleep=time.sleep, today=None):
        super().__init__()
        self._client = net.client(timeout=TIMEOUT, transport=transport, headers={"User-Agent": "kindly/1"})
        self._sleep = sleep
        self._today = today or timezone.localdate

    def _get(self, url: str, params: dict) -> dict:
        self.throttle()
        try:
            response = self._client.get(url, params=params)
        except httpx.TransportError:
            raise TransientError(gettext_noop("the source could not be reached")) from None
        if response.status_code == 429:
            raise RateLimited(retry_after=3600)
        if response.status_code >= 500:
            raise TransientError(
                gettext_noop("the source reported a temporary problem"), detail=f"HTTP {response.status_code}"
            )
        if response.status_code != 200:
            raise InvalidResponse(
                gettext_noop("the source answered with an unexpected status"), detail=f"HTTP {response.status_code}"
            )
        try:
            data = response.json()
        except ValueError:
            raise InvalidResponse(gettext_noop("the source did not answer with JSON")) from None
        if not isinstance(data, dict):
            raise InvalidResponse(gettext_noop("invalid page"))
        return data

    def place(self, credentials: dict) -> tuple[float, float, str]:
        """(latitude, longitude rounded to 0.1°, name) of the entered place."""
        name = str(credentials.get("place", "")).strip()[:100]
        if len(name) < 2:
            raise AuthError(gettext_noop("no place stored"))
        found = self._get(GEOCODE, {"name": name, "count": 1, "language": "de", "format": "json"}).get("results") or []
        town = re.split(r"\s*[-,/(]\s*", name)[0].strip()
        if not found and len(town) >= 2 and town != name:
            # a district the service does not know ("Musterstadt-Nord", request, 2026-12-20: its town
            found = (
                self._get(GEOCODE, {"name": town, "count": 1, "language": "de", "format": "json"}).get("results") or []
            )
        if not found or not isinstance(found[0], dict) or "latitude" not in found[0]:
            raise AuthError(gettext_noop("this place was not found"))
        hit = found[0]
        return round(float(hit["latitude"]), 1), round(float(hit["longitude"]), 1), str(hit.get("name", name))

    def verify(self, credentials: dict) -> AccountInfo:
        lat, lon, _name = self.place(credentials)
        return AccountInfo(external_id=f"{lat:.1f},{lon:.1f}")

    def fetch(self, credentials: dict, request: FetchRequest) -> Page:
        if request.data_type == "forecast":
            return self._forecast(credentials)
        if request.data_type != "daily":
            raise InvalidResponse(gettext_noop("this data type is no longer available"))
        lat, lon, _name = self.place(credentials)
        local = ZoneInfo(settings.TIME_ZONE)
        today = self._today()
        first = request.start.astimezone(local).date()
        last = min(request.end.astimezone(local).date(), today)
        if first > last:
            return Page(records=[], account_id=f"{lat:.1f},{lon:.1f}")
        recent = first >= today - timedelta(days=RECENT_DAYS)
        params = {
            "latitude": lat,
            "longitude": lon,
            "daily": ",".join(DAILY),
            "timezone": settings.TIME_ZONE,
            "start_date": (first - timedelta(days=1)).isoformat(),
            "end_date": last.isoformat(),
        }
        data = self._get(FORECAST if recent else ARCHIVE, params)
        return Page(records=list(records(data.get("daily") or {}, first, local)), account_id=f"{lat:.1f},{lon:.1f}")

    def _forecast(self, credentials: dict) -> Page:
        lat, lon, _name = self.place(credentials)
        params = {
            "latitude": lat,
            "longitude": lon,
            "daily": ",".join(FORECAST_DAILY),
            "timezone": settings.TIME_ZONE,
            "forecast_days": FORECAST_DAYS,
        }
        daily = self._get(FORECAST, params).get("daily") or {}
        return Page(records=forecast_records(daily, ZoneInfo(settings.TIME_ZONE)), account_id=f"{lat:.1f},{lon:.1f}")


def forecast_records(daily: dict, local) -> list[Record]:
    """One record per forecast day: key "forecast:<day>"."""
    days = daily.get("time") or []
    if not isinstance(days, list):
        raise InvalidResponse(gettext_noop("invalid page"))

    def value(key, i):
        column = daily.get(key)
        found = column[i] if isinstance(column, list) and i < len(column) else None
        return found if isinstance(found, (int, float)) and not isinstance(found, bool) else None

    def text(key, i):
        column = daily.get(key)
        return column[i] if isinstance(column, list) and i < len(column) and isinstance(column[i], str) else None

    found = []
    for i, day_text in enumerate(days):
        try:
            day = date.fromisoformat(day_text)
        except (TypeError, ValueError):
            continue
        hours = {k: value(k, i) for k in ("sunshine_duration", "daylight_duration")}
        payload = {
            "date": day.isoformat(),
            "code": value("weather_code", i),
            "temp_max": value("temperature_2m_max", i),
            "temp_min": value("temperature_2m_min", i),
            "precipitation": value("precipitation_sum", i),
            "rain_chance": value("precipitation_probability_max", i),
            "wind_max": value("wind_speed_10m_max", i),
            "uv_max": value("uv_index_max", i),
            "sunshine_h": round(hours["sunshine_duration"] / 3600, 1)
            if hours["sunshine_duration"] is not None
            else None,
            "daylight_h": round(hours["daylight_duration"] / 3600, 1)
            if hours["daylight_duration"] is not None
            else None,
            "sunrise": _hours(text("sunrise", i)),
            "sunset": _hours(text("sunset", i)),
        }
        at = datetime.combine(day, datetime.min.time(), local).astimezone(UTC)
        found.append(Record(key=f"forecast:{day.isoformat()}", payload=payload, occurred_at=at, occurred_tz=str(local)))
    return found


def _hours(value: str | None) -> float | None:
    """'2026-12-07T08:21' -> 8.35 (local clock time as hours)."""
    if not isinstance(value, str) or "T" not in value:
        return None
    try:
        clock = datetime.fromisoformat(value).time()
    except ValueError:
        return None
    return round(clock.hour + clock.minute / 60, 3)


def records(daily: dict, first: date, local) -> list[Record]:
    days = daily.get("time") or []
    if not isinstance(days, list):
        raise InvalidResponse(gettext_noop("invalid page"))

    def value(key, i):
        column = daily.get(key)
        found = column[i] if isinstance(column, list) and i < len(column) else None
        return found if isinstance(found, (int, float)) and not isinstance(found, bool) else None

    found = []
    for i, day_text in enumerate(days):
        try:
            day = date.fromisoformat(day_text)
        except (TypeError, ValueError):
            continue
        if day < first:
            continue  # the day before: only for the change of air pressure
        pressure, before = value("pressure_msl_mean", i), value("pressure_msl_mean", i - 1) if i else None
        payload = {
            "date": day.isoformat(),
            "temp_max": value("temperature_2m_max", i),
            "temp_min": value("temperature_2m_min", i),
            "temp_mean": value("temperature_2m_mean", i),
            "precipitation": value("precipitation_sum", i),
            "sunshine_h": round(value("sunshine_duration", i) / 3600, 2)
            if value("sunshine_duration", i) is not None
            else None,
            "daylight_h": round(value("daylight_duration", i) / 3600, 2)
            if value("daylight_duration", i) is not None
            else None,
            "sunrise": _hours(
                (daily.get("sunrise") or [None] * (i + 1))[i] if i < len(daily.get("sunrise") or []) else None
            ),
            "sunset": _hours(
                (daily.get("sunset") or [None] * (i + 1))[i] if i < len(daily.get("sunset") or []) else None
            ),
            "uv_max": value("uv_index_max", i),
            "radiation": value("shortwave_radiation_sum", i),
            "clouds": value("cloud_cover_mean", i),
            "pressure": pressure,
            "pressure_change": round(pressure - before, 1) if pressure is not None and before is not None else None,
            "humidity": value("relative_humidity_2m_mean", i),
            "wind_max": value("wind_speed_10m_max", i),
        }
        at = datetime.combine(day, datetime.min.time(), local).astimezone(UTC)
        found.append(Record(key=day.isoformat(), payload=payload, occurred_at=at, occurred_tz=str(local)))
    return found
