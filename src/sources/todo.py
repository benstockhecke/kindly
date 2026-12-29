"""
kindly's tasks in the person's task service (ADR-0091): which services are
connected, where kindly's tasks go, asking the worker to create one, and what
became of the tasks kindly created.
"""

from __future__ import annotations

from datetime import date, timedelta

from django.utils import timezone

from .models import RawRecord, SourceAction, SourceConnection
from .tasks import MAX_DAYS_AHEAD, title_ok

SERVICES = ("todoist", "clickup")
CREATE_TASK = "create_task"


def _adapter(source):
    from . import registry

    try:
        return registry.get(source)
    except registry.UnknownSource:
        return None


def choices(subject_id, source: str) -> list[tuple[str, str]]:
    """(id, name) of the projects or lists the person can choose from (synced names)."""
    adapter = _adapter(source)
    if adapter is None:
        return []
    rows = RawRecord.objects.filter(
        subject_id=subject_id, source=source, data_type=adapter.target_type, deleted_at__isnull=True
    ).values_list("payload", flat=True)
    found = [
        (str(p.get("id")), str(p.get("name") or ""))
        for p in rows
        if isinstance(p, dict) and p.get("id") and not p.get("section")  # Todoist's sections: not a place of their own
    ]
    return sorted(found, key=lambda c: c[1].lower())


def target(conn: SourceConnection) -> tuple[str, str] | None:
    chosen = (conn.options or {}).get("target")
    if not chosen:
        return None
    names = dict(choices(conn.subject_id, conn.source))
    return (chosen, names[chosen]) if chosen in names else None


def set_target(conn: SourceConnection, chosen: str) -> bool:
    if chosen and chosen not in dict(choices(conn.subject_id, conn.source)):
        return False
    conn.options = {**(conn.options or {}), "target": chosen or None}
    conn.save(update_fields=["options", "updated_at"])
    return True


def services(subject_id) -> list[dict]:
    """The connected task services with where kindly's tasks go."""
    found = []
    for conn in SourceConnection.objects.filter(subject_id=subject_id, source__in=SERVICES):
        adapter = _adapter(conn.source)
        if adapter is None:
            continue
        chosen = target(conn)
        found.append(
            {
                "source": conn.source,
                "label": str(adapter.label),
                "active": conn.status == "active",
                "target": chosen[1] if chosen else None,
                "connection": conn,
            }
        )
    return found


def check(subject_id, source: str | None, title, due) -> tuple[dict | None, str]:
    """A task kindly may propose: (proposal, "") or (None, reason)."""
    if not title_ok(title):
        return None, "title: 3 to 120 characters, one line, no links or addresses"
    today = timezone.localdate()
    when = None
    if due:
        try:
            when = date.fromisoformat(str(due))
        except ValueError:
            return None, "due date as YYYY-MM-DD"
        if not today <= when <= today + timedelta(days=MAX_DAYS_AHEAD):
            return None, f"due date from today up to {MAX_DAYS_AHEAD} days ahead"
    usable = [s for s in services(subject_id) if s["active"] and s["target"]]
    if source:
        usable = [s for s in usable if s["source"] == source]
    if not usable:
        if any(s["active"] for s in services(subject_id)):
            return None, (
                "the person has not chosen a project or list for kindly's tasks yet "
                "(Data sources, the task service's page)"
            )
        return None, "no task service (Todoist, ClickUp) is connected"
    chosen = usable[0]
    return {
        "kind": "task",
        "source": chosen["source"],
        "service": chosen["label"],
        "target_name": chosen["target"],
        "title": title.strip(),
        "due": when.isoformat() if when else None,
    }, ""


def request(subject_id, proposal: dict) -> SourceAction | None:
    """The person confirmed: the worker creates the task in the chosen place."""
    conn = SourceConnection.objects.filter(
        subject_id=subject_id, source=proposal.get("source"), status=SourceConnection.Status.ACTIVE
    ).first()
    chosen = target(conn) if conn else None
    found, _reason = check(subject_id, proposal.get("source"), proposal.get("title"), proposal.get("due"))
    if conn is None or chosen is None or found is None:
        return None
    return SourceAction.objects.create(
        subject_id=subject_id,
        connection=conn,
        kind=CREATE_TASK,
        payload={"title": found["title"], "due": found["due"], "target": chosen[0], "target_name": chosen[1]},
    )


def created(subject_id, limit: int = 20) -> list[dict]:
    """The tasks kindly created, newest first, with what became of them."""
    actions = list(
        SourceAction.objects.filter(subject_id=subject_id, kind=CREATE_TASK)
        .select_related("connection")
        .order_by("-created_at")[:limit]
    )
    ids = {a.result.get("id") for a in actions if isinstance(a.result, dict) and a.result.get("id")}
    open_ids = (
        set(
            RawRecord.objects.filter(
                subject_id=subject_id,
                source__in=SERVICES,
                data_type="tasks",
                source_key__in=ids,
                deleted_at__isnull=True,
            ).values_list("source_key", flat=True)
        )
        if ids
        else set()
    )
    done_ids = (
        set(
            RawRecord.objects.filter(
                subject_id=subject_id,
                source__in=SERVICES,
                data_type="completed",
                deleted_at__isnull=True,
                payload__id__in=list(ids),
            ).values_list("payload__id", flat=True)
        )
        if ids
        else set()
    )
    found = []
    for a in actions:
        task_id = a.result.get("id") if isinstance(a.result, dict) else None
        if a.status == SourceAction.Status.PENDING:
            state = "waiting"
        elif a.status == SourceAction.Status.FAILED or not task_id:
            state = "failed"
        elif task_id in done_ids:
            state = "done"
        elif task_id in open_ids:
            state = "open"
        else:
            state = "created"
        adapter = _adapter(a.connection.source)
        due = a.payload.get("due")
        found.append(
            {
                "title": a.payload.get("title", ""),
                "due": date.fromisoformat(due) if due else None,
                "state": state,
                "service": str(adapter.label) if adapter else a.connection.source,
                "target": a.payload.get("target_name", ""),
                "url": (a.result or {}).get("url", ""),
                "asked": a.created_at,
            }
        )
    return found
