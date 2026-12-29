"""This app's section of the personal data export (ADR-0098, accounts.data)."""

from __future__ import annotations

from core.contributions import export


def register() -> None:
    from .models import HomeLayout

    # The start page (ADR-0024): which widgets where, not values.
    export.add(
        "home_layout",
        lambda user: list(HomeLayout.objects.filter(subject_id=user.subject_id).values("widgets", "updated_at")),
        order=280,
    )
