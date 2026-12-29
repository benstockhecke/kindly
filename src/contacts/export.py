"""This app's section of the personal data export (ADR-0098, accounts.data): the address book."""

from __future__ import annotations

from core.contributions import export


def contacts(user) -> list:
    from core.sealed import readable

    from .models import Contact

    return readable(
        Contact.objects.filter(subject_id=user.subject_id).order_by("name"),
        "role",
        "name",
        "organisation",
        "phone",
        "email",
        "address",
        "note",
        "in_crisis_plan",
        "created_at",
        "updated_at",
        sealed=("note",),
    )


def register() -> None:
    export.add("contacts", contacts, order=340)
