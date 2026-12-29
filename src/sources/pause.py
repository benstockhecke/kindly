"""
Pausing a data source for everybody (ADR-0151): the emergency brake when a provider changes its interface, is down
or would block kindly for too many requests. While a source is paused the worker asks nothing of it (no fetching,
no checking of new connections, no actions such as writing into a calendar); connections, keys and data stay, and
the person's page says the administration paused it. Resuming continues where it stopped.

Stored on the one row of the schedule (``Schedule.paused``), which the worker reads anyway.
"""

from __future__ import annotations

# A paused job looks again this often, so resuming takes effect soon.
from datetime import timedelta

from django.utils import timezone

RECHECK = timedelta(minutes=15)


def paused() -> dict:
    """registry key -> {"since": ISO time, "note": text}."""
    from .models import Schedule

    return Schedule.objects.filter(pk=1).values_list("paused", flat=True).first() or {}


def is_paused(source: str) -> bool:
    return source in paused()


def pause(source: str, note: str = "") -> None:
    from .models import Schedule

    row, _created = Schedule.objects.get_or_create(pk=1)
    found = dict(row.paused or {})
    found[source] = {"since": timezone.now().isoformat(), "note": note[:200]}
    row.paused = found
    row.save(update_fields=["paused", "updated_at"])


def resume(source: str) -> None:
    from .models import Schedule

    row = Schedule.objects.filter(pk=1).first()
    if row is None or source not in (row.paused or {}):
        return
    found = dict(row.paused)
    found.pop(source)
    row.paused = found
    row.save(update_fields=["paused", "updated_at"])
