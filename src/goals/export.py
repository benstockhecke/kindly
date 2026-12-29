"""This app's section of the personal data export (ADR-0098, accounts.data)."""

from __future__ import annotations

from core.contributions import export


def goals(user) -> dict:
    """Goals and self-experiments (ADR-0055)."""
    from .models import Experiment, Goal
    from .views import text

    return {
        "goals": list(
            Goal.objects.filter(subject_id=user.subject_id).values(
                "concept", "target", "start_value", "by_date", "created_at"
            )
        ),
        "experiments": [
            {**text(e), "outcomes": e.outcomes, "start": e.start, "days": e.days}
            for e in Experiment.objects.filter(subject_id=user.subject_id)
        ],
    }


def register() -> None:
    export.add("goals_and_experiments", goals, order=150)
