"""
Du or Sie (design review 2026-12-08, decision 5.2, ADR-0111).

Every account chooses how kindly addresses it. The formal form is a complete second German catalogue,
``locale/de_Formal`` (language code ``de-formal``), activated per request for accounts that chose "Sie"; each
text keeps one source in the code. Mails go out in the form of the account they go to; an invited account that has
not chosen yet is addressed by its role: doctors, therapists and practices formally, everybody else informally.
"""

from __future__ import annotations

from django.conf import settings

# in core, so that every app (reminders, sharing ...) can ask it without importing accounts (ADR-0098)

FORMAL = "de-formal"
INFORMAL, POLITE = "du", "sie"
# roles that are addressed formally until the account chooses itself
FORMAL_ROLES = {"doctor", "therapist", "clinic", "lab", "therapy", "practice"}


def language_for(user=None, *, address: str | None = None) -> str:
    """The language code for this account: its own language, and for German with "Sie" the formal catalogue."""
    available = {code for code, _name in settings.LANGUAGES}
    language = getattr(user, "language", "") or settings.LANGUAGE_CODE
    if language not in available:
        language = settings.LANGUAGE_CODE
    address = address or getattr(user, "address", INFORMAL) or INFORMAL
    return FORMAL if language.startswith("de") and address == POLITE else language


def for_invited(professional: bool, relation: str = "") -> str:
    """The form for an account kindly creates by invitation, until its holder chooses."""
    return POLITE if professional or relation in FORMAL_ROLES else INFORMAL


def html_language(code: str | None) -> str:
    """For ``<html lang>`` and formats: "de-formal" is German."""
    return (code or settings.LANGUAGE_CODE).split("-")[0]
