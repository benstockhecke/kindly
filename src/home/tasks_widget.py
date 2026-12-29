"""
The newest tasks of a chosen space or project (ADR-0177, request, 2026-12-13: "ein Widget, welches mir die aktuellsten
Aufgaben aus dem gewählten Space anzeigt"; variant A).

kindly keeps the titles of open tasks only from the spaces (ClickUp) or projects (Todoist) chosen in a tasks widget,
encrypted with the note key (``sources.tasks.title_box``); the assistant never reads them. Which ones that are is
kept on the connection (``options["title_places"]``) whenever the start page is stored, and their tasks are fetched
again at once.
"""

from __future__ import annotations

from datetime import date

from django.utils import timezone

SERVICES = ("clickup", "todoist")
LINKS = {"clickup": "https://app.clickup.com/t/{id}", "todoist": "https://app.todoist.com/app/task/{id}"}


def places(subject_id) -> list[tuple[str, str]]:
    """("<service>:<space or project id>", name) of the connected task services, from what was synced."""
    from sources.models import RawRecord, SourceConnection

    connected = set(
        SourceConnection.objects.filter(subject_id=subject_id, source__in=SERVICES).values_list("source", flat=True)
    )
    found: dict[str, str] = {}
    if "clickup" in connected:
        for p in RawRecord.objects.filter(
            subject_id=subject_id, source="clickup", data_type="lists", deleted_at__isnull=True
        ).values_list("payload", flat=True):
            if isinstance(p, dict) and p.get("space"):
                found[f"clickup:{p['space']}"] = f"ClickUp · {p.get('space_name') or p['space']}"
    if "todoist" in connected:
        for p in RawRecord.objects.filter(
            subject_id=subject_id, source="todoist", data_type="projects", deleted_at__isnull=True
        ).values_list("payload", flat=True):
            if isinstance(p, dict) and p.get("id") and not p.get("project"):  # projects, not their sections
                found[f"todoist:{p['id']}"] = f"Todoist · {p.get('name') or p['id']}"
    return sorted(found.items(), key=lambda item: item[1].lower())


def keep_titles(subject_id, widgets: list) -> None:
    """After the start page was stored: the task services keep titles from exactly the chosen places."""
    from sources.models import SourceConnection, SyncState
    from sources.tasks import TITLE_PLACES

    chosen: dict[str, set[str]] = {s: set() for s in SERVICES}
    for w in widgets:
        if w.get("type") == "tasks":
            service, _sep, place = str((w.get("s") or {}).get("place") or "").partition(":")
            if service in chosen and place:
                chosen[service].add(place)
    for conn in SourceConnection.objects.filter(subject_id=subject_id, source__in=SERVICES):
        wanted = sorted(chosen[conn.source])
        if sorted((conn.options or {}).get(TITLE_PLACES) or []) == wanted:
            continue
        conn.options = {**(conn.options or {}), TITLE_PLACES: wanted}
        conn.save(update_fields=["options", "updated_at"])
        SyncState.objects.filter(connection=conn, data_type="tasks").update(next_run_at=timezone.now())


def body(widget, ctx) -> dict:
    from core import notes
    from sources.models import RawRecord
    from sources.tasks import title_ref

    subject_id = ctx["subject_id"]
    settings = widget["s"]
    offered = dict(places(subject_id))
    chosen = settings.get("place") or ""
    service, _sep, place = chosen.partition(":")
    out = {"place": chosen, "name": offered.get(chosen, ""), "items": [], "open": 0, "state": "choose"}
    if not chosen or chosen not in offered:
        out["state"] = "choose" if offered else "none"
        return out
    key = "space" if service == "clickup" else "project"
    rows = RawRecord.objects.filter(
        subject_id=subject_id, source=service, data_type="tasks", deleted_at__isnull=True, **{f"payload__{key}": place}
    ).values_list("source_key", "payload")
    today = timezone.localdate()
    items, waiting = [], False
    for task_id, p in rows:
        if not isinstance(p, dict) or p.get("subtask"):
            continue
        if not p.get("title"):
            waiting = True  # fetched before the place was chosen: the title comes with the next fetch
            continue
        try:
            title = str(notes.decrypt(p["title"], subject_id=subject_id, ref=title_ref(service, task_id))["t"])
        except Exception:  # noqa: BLE001 - a title that cannot be read is left out
            continue
        due = _day(p.get("due"))
        items.append(
            {
                "title": title,
                "due": due,
                "overdue": bool(due and due < today),
                "added": str(p.get("added_at") or ""),
                "href": LINKS[service].format(id=task_id),
            }
        )
    # what is due first, then the newest
    items.sort(key=lambda i: (i["due"] is None, i["due"] or date.max, _neg(i["added"])))
    out.update(
        items=items[: settings["count"]],
        open=len(items),
        state="ok" if items else ("waiting" if waiting else "empty"),
    )
    return out


def _day(text) -> date | None:
    try:
        return date.fromisoformat(str(text)[:10]) if text else None
    except ValueError:
        return None


def _neg(text: str) -> str:
    """Sort keys of ISO times, newest first."""
    return "".join(chr(0x10FFFF - ord(c)) for c in text)
