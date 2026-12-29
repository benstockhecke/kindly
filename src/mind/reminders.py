"""The diary's reminder (ADR-0098): "How are you?" at the times the person
chose, done once there is an entry from an hour before on."""

from __future__ import annotations

from datetime import datetime, timedelta

from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


def _checkin_done(reminder, day, time) -> bool:
    """An entry in the diary from an hour before the time on."""
    from .diary import _entries

    at = timezone.make_aware(datetime.combine(day, datetime.strptime(time, "%H:%M").time())) - timedelta(hours=1)
    return _entries(reminder.subject_id).filter(occurred_at__gte=at, occurred_at__lt=at + timedelta(hours=12)).exists()


def register_kind() -> None:
    from reminders.kinds import Kind, register

    register(
        Kind(
            "checkin",
            _("Check-in in the diary"),
            lambda r: str(_("How are you? A short entry in the diary")),
            lambda r: reverse("mind:diary"),
            _checkin_done,
            own=True,
        )
    )
