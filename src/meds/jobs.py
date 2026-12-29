"""This app's kinds of work for the worker (ADR-0099): a package photo and
a lookup of the active ingredient, while the person waits on the page."""

from __future__ import annotations

from core.jobs import INTERACTIVE, Kind, register


def _photos():
    from .models import MedicationPhoto

    return (
        MedicationPhoto.objects.filter(reading__status="pending")
        .order_by("created_at")
        .values_list("pk", "subject_id")[:20]
    )


def _lookups():
    from .models import MedicationLookup

    return (
        MedicationLookup.objects.filter(status=MedicationLookup.PENDING)
        .order_by("created_at")
        .values_list("pk", "subject_id")[:20]
    )


def register_kinds() -> None:
    from . import reading

    register(Kind("meds.photo", INTERACTIVE, _photos, lambda ref, subject_id: reading.read_photo(int(ref), subject_id)))
    register(
        Kind("meds.lookup", INTERACTIVE, _lookups, lambda ref, subject_id: reading.run_lookup(int(ref), subject_id))
    )
