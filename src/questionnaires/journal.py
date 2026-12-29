"""A questionnaire's line in "My entries" (health.journal, ADR-0098)."""

from __future__ import annotations

from core.contributions import journal_texts


def questionnaire(record) -> str:
    from .instruments import INSTRUMENTS

    instrument = INSTRUMENTS.get(record.payload.get("instrument"))
    name = instrument.name if instrument else record.payload.get("instrument", "")
    return f"{name}: {record.payload.get('total')}"


def register() -> None:
    journal_texts.add("questionnaire", questionnaire)
