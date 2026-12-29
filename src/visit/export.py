"""This app's section of the personal data export (ADR-0098, accounts.data)."""

from __future__ import annotations

from core.contributions import export


def visit(user) -> dict:
    """Questions for the appointment and the emergency card (ADR-0052)."""
    from .models import EmergencyCard, VisitNote
    from .views import _open

    note = VisitNote.objects.filter(subject_id=user.subject_id).first()
    card = EmergencyCard.objects.filter(subject_id=user.subject_id).first()
    return {
        "questions": _open(note, user.subject_id, f"visit-{user.subject_id}").get("questions", ""),
        "emergency_card": {
            **_open(card, user.subject_id, f"emergency-{user.subject_id}"),
            "contacts": card.contacts if card else [],
        },
    }


def register() -> None:
    export.add("appointment_and_emergency", visit, order=130)
