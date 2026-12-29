"""This app's sections of the personal data export (ADR-0098, accounts.data).
The common model (ADR-0015) is derived from the raw records; it is included
so the export is readable without knowing every source's format."""

from __future__ import annotations

from core.contributions import export


def register() -> None:
    from .models import ChartAxes, Episode, EpisodeLink, LinkingChoice, MonthView, Observation, SourcePriority

    # Row by row (ADR-0113): the two largest sections after the raw records.
    export.add(
        "values",
        lambda user: (
            Observation.objects.filter(subject_id=user.subject_id)
            .order_by("day", "concept_id")
            .values(
                "concept_id",
                "concept__unit",
                "value",
                "original_value",
                "original_unit",
                "day",
                "start",
                "end",
                "tz",
                "source",
                "provenance",
                "episode_id",
            )
            .iterator(chunk_size=2000)
        ),
        order=220,
    )
    export.add(
        "episodes",
        lambda user: (
            Episode.objects.filter(subject_id=user.subject_id)
            .order_by("start")
            .values("id", "kind_id", "day", "start", "end", "tz", "source", "provenance", "detail")
            .iterator(chunk_size=2000)
        ),
        order=230,
    )
    # The person's linking method and own decisions (ADR-0016).
    export.add(
        "linking_choices",
        lambda user: list(
            LinkingChoice.objects.filter(subject_id=user.subject_id)
            .order_by("kind")
            .values("kind", "method", "params", "updated_at")
        ),
        order=240,
    )
    export.add(
        "linking_decisions",
        lambda user: list(
            EpisodeLink.objects.filter(subject_id=user.subject_id)
            .order_by("created_at")
            .values("kind", "first_id", "second_id", "decision", "created_at")
        ),
        order=250,
    )
    export.add(
        "source_order",
        lambda user: (
            SourcePriority.objects.filter(subject_id=user.subject_id).values_list("order", flat=True).first() or {}
        ),
        order=290,
    )
    export.add(
        "month_values",
        lambda user: list(
            MonthView.objects.filter(subject_id=user.subject_id).values_list("codes", flat=True).first() or []
        ),
        order=300,
    )
    export.add(
        "chart_axes",
        lambda user: ChartAxes.objects.filter(subject_id=user.subject_id).values_list("axes", flat=True).first() or {},
        order=305,
    )
