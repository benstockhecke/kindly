"""
A habit the assistant proposes and the person confirms, created in their habit service (ADR-0170): today Habitify.
Like a task (sources.todo): the web only asks, the worker holds the key and creates it; the settings of the
connection (sources.write_settings) say how it is made there.
"""

from __future__ import annotations

from datetime import date

from django.utils import timezone

from .models import SourceAction, SourceConnection
from .tasks import title_ok

SERVICES = ("habitify",)
CREATE_HABIT = "create_habit"
WEEKDAYS = range(7)  # Monday is 0, as in kindly's plan


def _adapter(source):
    from . import registry

    try:
        return registry.get(source)
    except registry.UnknownSource:
        return None


def _service(subject_id, source: str | None):
    conns = SourceConnection.objects.filter(
        subject_id=subject_id, source__in=SERVICES, status=SourceConnection.Status.ACTIVE
    )
    if source:
        conns = conns.filter(source=source)
    for conn in conns:
        adapter = _adapter(conn.source)
        if adapter is not None and hasattr(adapter, "create_habit"):
            return conn, adapter
    return None, None


def check(subject_id, title, weekdays=None, source: str | None = None) -> tuple[dict | None, str]:
    """A habit kindly may propose: (proposal, "") or (None, reason)."""
    if not title_ok(title):
        return None, "title: 3 to 120 characters, one line, no links or addresses"
    days = sorted({int(d) for d in weekdays or [] if isinstance(d, int) and d in WEEKDAYS})
    if weekdays and not days:
        return None, "weekdays as numbers 0 (Monday) to 6 (Sunday)"
    conn, adapter = _service(subject_id, source)
    if conn is None:
        return None, "no habit service (Habitify) is connected"
    return {
        "kind": "habit",
        "source": conn.source,
        "service": str(adapter.label),
        "title": title.strip(),
        "weekdays": days,
    }, ""


def request(subject_id, proposal: dict) -> SourceAction | None:
    """The person confirmed: the worker creates the habit."""
    found, _reason = check(subject_id, proposal.get("title"), proposal.get("weekdays"), proposal.get("source"))
    conn, _adapter_found = _service(subject_id, proposal.get("source"))
    if found is None or conn is None:
        return None
    return SourceAction.objects.create(
        subject_id=subject_id,
        connection=conn,
        kind=CREATE_HABIT,
        payload={"title": found["title"], "weekdays": found["weekdays"], "start": timezone.localdate().isoformat()},
    )


def run(action, adapter, credentials) -> dict:
    """In the worker: create it, with the connection's settings (checked again: they may have changed)."""
    from . import write_settings

    plan = action.payload
    if not title_ok(plan.get("title")) or not hasattr(adapter, "create_habit"):
        return {"error": "not_possible"}
    days = [int(d) for d in plan.get("weekdays") or [] if int(d) in WEEKDAYS]
    return adapter.create_habit(
        credentials,
        plan["title"].strip(),
        days,
        date.fromisoformat(plan["start"]),
        write_settings.values(action.connection, adapter),
    )
