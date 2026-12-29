"""Weather and daylight in the common model (ADR-0094): one value per day each."""

from __future__ import annotations

from health.mapping import Result, add, day_of, mapper
from health.models import Provenance

FIELDS = {
    "temp_max": "kindly:weather.temp_max",
    "temp_min": "kindly:weather.temp_min",
    "temp_mean": "kindly:weather.temp_mean",
    "precipitation": "kindly:weather.precipitation",
    "sunshine_h": "kindly:weather.sunshine",
    "daylight_h": "kindly:weather.daylight",
    "sunrise": "kindly:weather.sunrise",
    "sunset": "kindly:weather.sunset",
    "uv_max": "kindly:weather.uv",
    "radiation": "kindly:weather.radiation",
    "clouds": "kindly:weather.clouds",
    "pressure": "kindly:weather.pressure",
    "pressure_change": "kindly:weather.pressure_change",
    "humidity": "kindly:weather.humidity",
    "wind_max": "kindly:weather.wind",
}


@mapper("weather", "daily", 1)
def weather_day(payload, record):
    observations: list = []
    day = day_of(payload.get("date")) if isinstance(payload, dict) else None
    if day is not None:
        for key, code in FIELDS.items():
            add(observations, code, payload.get(key), day)
    return Result(Provenance.ESTIMATE, observations=observations)
