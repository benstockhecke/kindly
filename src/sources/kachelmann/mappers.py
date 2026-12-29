"""Measured weather in the common model (ADR-0094): the same values as the weather source, measured."""

from __future__ import annotations

from health.mapping import Result, add, day_of, mapper
from health.models import Provenance

from ..weather.mappers import FIELDS


@mapper("kachelmann", "station_daily", 1)
def station_day(payload, record):
    observations: list = []
    day = day_of(payload.get("date")) if isinstance(payload, dict) else None
    if day is not None:
        for key, code in FIELDS.items():
            if key in payload:
                add(observations, code, payload.get(key), day)
    return Result(Provenance.APP, observations=observations)  # measured: before the model values (estimate)
