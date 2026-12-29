"""
Actions at a source (ADR-0056), done by the worker in the person's
context: "create_routine" in Hevy, "create_task" in Todoist or ClickUp
(ADR-0091). The plan names exercises as
text; they are matched to the person's own Hevy exercise templates (synced
as raw records) by name. Exercises without a match are reported, not
guessed.
"""

from __future__ import annotations

import logging

from django.db import transaction
from django.utils import timezone

from core.rls import session_subject
from core.routers import DATABASE

from .models import RawRecord, SourceAction, SourceConnection

logger = logging.getLogger("kindly.worker")
CREATE_ROUTINE = "create_routine"
CREATE_TASK = "create_task"  # sources.todo


def _normal(text: str) -> str:
    return " ".join(str(text).lower().replace("(", " ").replace(")", " ").split())


def match_templates(subject_id, names: list[str]) -> dict:
    """name -> template id, from the person's synced Hevy templates: an exact
    name first, else the only template whose name contains it."""
    templates = {}
    for payload in RawRecord.objects.filter(
        subject_id=subject_id, source="hevy", data_type="exercise_templates", deleted_at__isnull=True
    ).values_list("payload", flat=True):
        if isinstance(payload, dict) and payload.get("id") and payload.get("title"):
            templates[_normal(payload["title"])] = str(payload["id"])
    found = {}
    for name in names:
        key = _normal(name)
        if key in templates:
            found[name] = templates[key]
            continue
        partial = [tid for title, tid in templates.items() if key and key in title]
        if len(partial) == 1:
            found[name] = partial[0]
    return found


def _run(action, adapter, credentials) -> dict:
    plan = action.payload
    names = [e["name"] for e in plan.get("exercises", [])]
    matched = match_templates(action.subject_id, names)
    exercises = [
        {
            "exercise_template_id": matched[e["name"]],
            "rest_seconds": 90,
            "sets": [{"reps": e.get("reps"), "weight_kg": e.get("weight_kg")}]
            * max(1, min(10, int(e.get("sets") or 1))),
        }
        for e in plan.get("exercises", [])
        if e["name"] in matched
    ]
    missing = [n for n in names if n not in matched]
    if not exercises:
        return {"error": "no_match", "missing": missing}
    routine_id = adapter.create_routine(
        credentials, {"title": plan.get("title", "kindly"), "notes": plan.get("notes", ""), "exercises": exercises}
    )
    return {"routine_id": routine_id, "missing": missing, "created": len(exercises)}


def _task(action, adapter, credentials) -> dict:
    """A task the person confirmed (ADR-0091), into the place chosen for kindly
    (checked again here: the choice may have changed since)."""
    from datetime import date

    from .tasks import title_ok
    from .todo import target

    plan = action.payload
    chosen = target(action.connection)
    if chosen is None or chosen[0] != plan.get("target") or not title_ok(plan.get("title")):
        return {"error": "not_possible"}
    from .write_settings import values

    due = date.fromisoformat(plan["due"]) if plan.get("due") else None
    return adapter.create_task(credentials, chosen[0], plan["title"].strip(), due, values(action.connection, adapter))


def _linked(action, adapter, credentials) -> dict:
    from datetime import date

    from .linked import LINK
    from .tasks import title_ok
    from .todo import target
    from .write_settings import values

    plan = action.payload
    if not getattr(adapter, "links", False):
        return {"error": "not_possible"}
    if action.kind == LINK:
        chosen = target(action.connection) if adapter.target_type else None
        if (adapter.target_type and (chosen is None or chosen[0] != plan.get("target"))) or not title_ok(
            plan.get("title")
        ):
            return {"error": "not_possible"}
        return adapter.create_recurring(
            credentials,
            chosen[0] if chosen else None,
            plan["title"].strip(),
            [int(d) for d in plan.get("weekdays") or [] if 0 <= int(d) <= 6],
            plan.get("at"),
            date.fromisoformat(plan["start"]),
            values(action.connection, adapter),
        )
    return adapter.complete(credentials, str(plan["id"]), date.fromisoformat(plan["day"]))


def pending(limit: int = 5) -> list[tuple[int, object]]:
    return list(SourceAction.objects.filter(status=SourceAction.Status.PENDING).values_list("pk", "subject_id")[:limit])


def process_pending(limit: int = 5) -> int:
    found = pending(limit)
    for action_id, subject_id in found:
        run_action(action_id, subject_id)
    return len(found)


def run_action(action_id, subject_id) -> bool:
    """Carry out one action at a source. Returns False if another worker has it."""
    from . import registry
    from .sync import load_credentials

    with session_subject(subject_id), transaction.atomic(using=DATABASE):
        action = (
            SourceAction.objects.select_for_update(skip_locked=True)
            .filter(pk=action_id, status=SourceAction.Status.PENDING)
            .select_related("connection")
            .first()
        )
        if action is None:
            return False
        from core.jobs import Later

        from .pause import is_paused

        if is_paused(action.connection.source):
            raise Later  # paused by the administration (ADR-0151): the action waits, untouched
        result, status = {}, SourceAction.Status.FAILED
        try:
            conn = action.connection
            from .habits_out import CREATE_HABIT
            from .habits_out import run as create_habit
            from .hevy_out import HEVY_WRITE
            from .hevy_out import run as hevy_write
            from .linked import COMPLETE, LINK

            if conn.status != SourceConnection.Status.ACTIVE or action.kind not in (
                CREATE_ROUTINE,
                CREATE_TASK,
                CREATE_HABIT,
                HEVY_WRITE,
                LINK,
                COMPLETE,
            ):
                result = {"error": "not_possible"}
            elif action.kind in (LINK, COMPLETE):  # kindly's plan in the task or habit service (ADR-0139)
                result = _linked(action, registry.get(conn.source), load_credentials(conn))
                status = SourceAction.Status.DONE if "id" in result or result.get("ok") else SourceAction.Status.FAILED
            elif action.kind == HEVY_WRITE:  # a routine or workout the person confirmed in the chat (ADR-0188)
                result = hevy_write(action, registry.get(conn.source), load_credentials(conn))
                status = SourceAction.Status.DONE if result.get("id") else SourceAction.Status.FAILED
            elif action.kind == CREATE_HABIT:  # a habit the person confirmed (ADR-0170)
                result = create_habit(action, registry.get(conn.source), load_credentials(conn))
                status = SourceAction.Status.DONE if "id" in result else SourceAction.Status.FAILED
            elif action.kind == CREATE_TASK:
                result = _task(action, registry.get(conn.source), load_credentials(conn))
                status = SourceAction.Status.DONE if "id" in result else SourceAction.Status.FAILED
            else:
                adapter = registry.get(conn.source)
                result = _run(action, adapter, load_credentials(conn))
                status = SourceAction.Status.DONE if "routine_id" in result else SourceAction.Status.FAILED
        except Exception as exc:  # noqa: BLE001 - one action must not stop the worker
            logger.warning("source action failed: %s", type(exc).__name__)
            result = {"error": "source"}
        SourceAction.objects.filter(pk=action.pk).update(status=status, result=result, done_at=timezone.now())
    return True
