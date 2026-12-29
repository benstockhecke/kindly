"""This app's sections of the personal data export (ADR-0098, accounts.data)."""

from __future__ import annotations

from core.contributions import export
from core.sealed import readable


def register() -> None:
    from .models import AnalysisRun, Board, NamedPeriod, TrendList

    # Analysis orders and their results (ADR-0017); the features are derived
    # from "values" and are not exported separately.
    export.add(
        "analyses",
        lambda user: list(
            AnalysisRun.objects.filter(subject_id=user.subject_id)
            .order_by("created_at")
            .values(
                "recipe",
                "recipe_version",
                "params",
                "requested_by",
                "status",
                "created_at",
                "finished_at",
                "data_from",
                "data_to",
                "result",
            )
        ),
        order=260,
    )
    # The tabs of the analysis workspace (ADR-0021): which values, not values.
    export.add(
        "analysis_boards",
        lambda user: readable(
            Board.objects.filter(subject_id=user.subject_id).order_by("position", "id"),
            "name",
            "position",
            "config",
            "created_at",
            "updated_at",
            sealed=("name",),
        ),
        order=270,
    )
    export.add(
        "named_periods",
        lambda user: readable(
            NamedPeriod.objects.filter(subject_id=user.subject_id), "name", "start", "end", sealed=("name",)
        ),
        order=310,
    )
    export.add(
        "watched_trends",
        lambda user: list(
            TrendList.objects.filter(subject_id=user.subject_id).values("items", "striking_size", "updated_at")
        ),
        order=320,
    )
