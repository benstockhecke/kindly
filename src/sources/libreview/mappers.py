"""LibreView export -> the day's glucose values (Zielgruppen Z11, ADR-0133)."""

from health.glucose import day_result
from health.mapping import mapper


@mapper("libreview", "glucose", 1)
def glucose_day(payload, record):
    return day_result(payload)
