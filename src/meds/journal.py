"""Medications taken, skipped and side effects in "My entries" (health.journal, ADR-0098)."""

from __future__ import annotations

from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from core.contributions import journal_rows

EVENT_WORDS = {"taken": _("taken"), "skipped": _("skipped"), "effect": _("side effect")}


def rows(subject_id, start, end) -> list:
    from .models import MedicationEvent
    from .service import label

    found = []
    for e in MedicationEvent.objects.filter(subject_id=subject_id, day__gte=start, day__lte=end).select_related(
        "medication"
    ):
        word = EVENT_WORDS.get(e.kind, e.kind)
        found.append(
            {
                "day": e.day,
                "time": timezone.localtime(e.at).time(),
                "at": e.at,
                "text": f"{label(e.medication)}: {word}",
                "url": reverse("meds:index"),
            }
        )
    return found


def register() -> None:
    journal_rows.add("meds", rows)
