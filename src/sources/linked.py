"""
Tasks of kindly's plan in the person's task or habit service, both ways (request, 2026-12-09: "1. b"; ADR-0139).

* The person links a running task of their plan to a connected service (Todoist: a recurring task in the
  project chosen for kindly; Habitify: a good habit on the plan's weekdays). They choose the title that
  goes there: it may be plainer than the one in kindly, since others may see that list.
* Ticked in kindly: the worker marks it done there (Todoist closes the task, which moves it to its next
  day; Habitify gets a "completed" for that day).
* Done there: the synced raw records (Todoist's completed tasks, Habitify's journal) are read when the plan
  is shown, and those days are ticked in kindly too.

Only "done" travels, never "not done": unticking stays on its side. kindly never deletes anything there;
ending the link leaves the task or habit as it is.

The web process only asks (SourceAction) and reads raw records; only the worker can read the key.
"""

from __future__ import annotations

from datetime import date

from .models import RawRecord, SourceAction, SourceConnection
from .tasks import title_ok

LINK, COMPLETE, UNLINK = "link_task", "complete_task", "unlink_task"
SOURCES = ("todoist", "habitify")


def _adapter(source):
    from . import registry

    try:
        found = registry.get(source)
    except registry.UnknownSource:
        return None
    return found if getattr(found, "links", False) else None


def targets(subject_id) -> list[dict]:
    """The services a task can be linked to now: active, and for Todoist with a project chosen for kindly."""
    from .todo import target

    found = []
    for conn in SourceConnection.objects.filter(
        subject_id=subject_id, source__in=SOURCES, status=SourceConnection.Status.ACTIVE
    ):
        adapter = _adapter(conn.source)
        if adapter is None:
            continue
        chosen = target(conn) if adapter.target_type else None
        if adapter.target_type and chosen is None:
            continue  # Todoist: first choose where kindly's tasks go
        found.append({"source": conn.source, "label": str(adapter.label), "connection": conn, "target": chosen})
    return found


def links(subject_id) -> dict[str, list[dict]]:
    """Per task uid: its links, newest state per service ({"source", "label", "status", "id"})."""
    found: dict[str, dict[str, dict]] = {}
    for a in (
        SourceAction.objects.filter(subject_id=subject_id, kind__in=(LINK, UNLINK))
        .select_related("connection")
        .order_by("created_at")
    ):
        adapter = _adapter(a.connection.source)
        if adapter is None:
            continue
        mine = found.setdefault(a.ref, {})
        if a.kind == UNLINK:
            mine.pop(a.connection.source, None)
            continue
        mine[a.connection.source] = {
            "source": a.connection.source,
            "label": str(adapter.label),
            "status": a.status,
            "id": (a.result or {}).get("id"),
            "url": (a.result or {}).get("url"),
            "connection": a.connection,
        }
    return {uid: list(by.values()) for uid, by in found.items() if by}


def request_link(subject_id, task, source: str, title: str) -> str:
    """Ask the worker to create it there; "" when asked, else what is wrong."""
    if task.status != "active" or task.kind not in ("homework", "training", "measure"):
        return "not_linkable"
    if not title_ok(title):
        return "title"
    chosen = next((t for t in targets(subject_id) if t["source"] == source), None)
    if chosen is None:
        return "no_service"
    if any(link["source"] == source for link in links(subject_id).get(str(task.uid), [])):
        return "linked"
    SourceAction.objects.create(
        subject_id=subject_id,
        connection=chosen["connection"],
        kind=LINK,
        ref=str(task.uid),
        payload={
            "title": title.strip(),
            "weekdays": list(task.weekdays or []),
            "at": (task.times or [None])[0],
            "start": task.start.isoformat(),
            "target": chosen["target"][0] if chosen["target"] else None,
        },
    )
    return ""


def unlink(subject_id, task, source: str) -> None:
    """End the link; what is there stays."""
    for link in links(subject_id).get(str(task.uid), []):
        if link["source"] == source:
            SourceAction.objects.create(
                subject_id=subject_id,
                connection=link["connection"],
                kind=UNLINK,
                ref=str(task.uid),
                status=SourceAction.Status.DONE,
            )


def done_there(subject_id, link: dict) -> set[str]:
    adapter = _adapter(link["source"])
    if adapter is None or not link.get("id"):
        return set()
    payloads = RawRecord.objects.filter(
        subject_id=subject_id, source=link["source"], data_type=adapter.link_data_type, deleted_at__isnull=True
    ).values_list("payload", flat=True)
    return adapter.done_days([p for p in payloads if isinstance(p, dict)], link["id"])


def days_done(subject_id, found: list[dict]) -> set[str]:
    """The days done in the linked services (careplan ticks them in kindly too)."""
    days = set()
    for link in found:
        if link["status"] == SourceAction.Status.DONE:
            days |= done_there(subject_id, link)
    return days


def push(subject_id, task, day: date) -> None:
    """Ticked in kindly: mark it done in every linked service where it is not done yet."""
    for link in links(subject_id).get(str(task.uid), []):
        if link["status"] != SourceAction.Status.DONE or not link.get("id"):
            continue
        if day.isoformat() in done_there(subject_id, link):
            continue  # done there already (and Todoist would move on to the next day)
        SourceAction.objects.create(
            subject_id=subject_id,
            connection=link["connection"],
            kind=COMPLETE,
            ref=str(task.uid),
            payload={"id": link["id"], "day": day.isoformat()},
        )
