"""
The assistant asks the data sources of one area for their newest data (request, 2026-12-17: "Synchronisationen anstoßen,
wenn er ein bestimmtes Thema hat, z. B. Trinkvolumen oder Ernährung").

Which sources: those that delivered values or episodes of the area's domains in the last SINCE days, never the
person's own entries. What it does is what "sync now" on a source's page does (sources.views.start_sync): it moves the
schedule to now. The worker fetches within a few minutes; a source that is paused for everybody (ADR-0151), not
connected, running right now, held back by its rate limit (IMP-07) or asked a moment ago is left alone.
"""

from __future__ import annotations

from datetime import timedelta

from django.utils import timezone

SINCE = timedelta(days=60)
FRESH = timedelta(minutes=10)  # asked or fetched this recently: not again


def sources_of(subject_id, domains) -> list[str]:
    """The sources that delivered data of these domains for the person lately."""
    from health.manual import SOURCE
    from health.models import Episode, Observation

    since = timezone.localdate() - SINCE
    domains = list(domains)
    found = set(
        Observation.objects.filter(subject_id=subject_id, day__gte=since, concept__domains__overlap=domains)
        .exclude(source=SOURCE)
        .values_list("source", flat=True)
        .distinct()
    )
    found |= set(
        Episode.objects.filter(subject_id=subject_id, day__gte=since, kind__domains__overlap=domains)
        .exclude(source=SOURCE)
        .values_list("source", flat=True)
        .distinct()
    )
    return sorted(found)


def fetch_soon(subject_id, domains) -> dict:
    """Move the schedule of those sources to now: {"started": [...], "fresh": [...], "not now": [...]}, by name."""
    from sources import registry
    from sources.models import ImportRun, SourceConnection, SyncState
    from sources.pause import paused

    now = timezone.now()
    stopped = paused()
    result = {"started": [], "fresh": [], "not now": []}
    for source in sources_of(subject_id, domains):
        try:
            adapter = registry.get(source)
        except registry.UnknownSource:
            continue  # kindly's own derived values, files
        name = str(adapter.label)
        conn = SourceConnection.objects.filter(subject_id=subject_id, source=source).first()
        if conn is None or getattr(adapter, "writes", False):
            continue
        if source in stopped or conn.status != SourceConnection.Status.ACTIVE:
            result["not now"].append(name)
            continue
        states = SyncState.objects.filter(connection=conn).exclude(data_type__in=conn.switched_off or [])
        running = ImportRun.objects.filter(connection=conn, status=ImportRun.Status.RUNNING).values_list(
            "data_type", flat=True
        )
        due = (
            states.exclude(data_type__in=list(running))
            .exclude(last_error_kind="rate", next_run_at__gt=now)
            .exclude(last_attempt_at__gt=now - FRESH)
            .exclude(next_run_at__lte=now)  # already due: the worker takes it anyway
        )
        if due.update(next_run_at=now):
            result["started"].append(name)
        elif states.exists():
            result["fresh"].append(name)
    return result
