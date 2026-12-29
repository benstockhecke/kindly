"""This app's section of the personal data export (ADR-0098, accounts.data)."""

from __future__ import annotations

from core.contributions import export


def women(user) -> dict:
    """Phase of life and dates (ADR-0053); the day's entries are raw records."""
    from .service import settings

    return {k: v for k, v in settings(user.subject_id).items()}


def register() -> None:
    export.add("womens_health_settings", women, order=140)
