"""This app's kind of work for the worker (ADR-0099)."""

from __future__ import annotations

from core.jobs import SOON, Kind, register


def register_kinds() -> None:
    from . import labread

    register(
        Kind(
            "documents.labread",
            SOON,
            lambda: labread.pending(limit=20),
            lambda ref, subject_id: labread.read(int(ref), subject_id),
            seconds=10 * 60,
        )
    )
