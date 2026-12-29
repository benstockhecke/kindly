"""
Todoist with the person's personal key (ADR-0091; sources/tasks.py).
API: https://developer.todoist.com/api/v1/ (unified API v1).
"""

from __future__ import annotations

from datetime import timedelta

from django.utils.dateparse import parse_datetime
from django.utils.translation import gettext_lazy as _
from django.utils.translation import gettext_noop

from ..adapters import AccountInfo, Capabilities, DataType, FetchRequest, InvalidResponse, Page, Record, SourceError
from ..tasks import DAILY_DESC, DONE_DESC, OPEN_DESC, TaskService
from ..write_settings import REMINDERS, Field, priorities

PAGE = 200
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def _titled(kept: dict, task: dict, request) -> dict:
    """With the title, encrypted, if its project is chosen for the tasks widget (ADR-0177)."""
    from ..tasks import title_box

    box = title_box(request, "todoist", kept["id"], kept["project"], task.get("content"))
    return {**kept, "title": box} if box else kept


def _kept(task: dict) -> dict:
    due, deadline = task.get("due") or {}, task.get("deadline") or {}
    return {
        "id": str(task.get("id", "")),
        "project": str(task.get("project_id") or ""),
        "due": due.get("date") if isinstance(due, dict) else None,
        "deadline": deadline.get("date") if isinstance(deadline, dict) else None,
        "recurring": bool(isinstance(due, dict) and due.get("is_recurring")),
        "priority": task.get("priority"),
        "added_at": task.get("added_at"),
        "subtask": bool(task.get("parent_id")),
    }


def _places(conn, sections: bool) -> list[tuple[str, str, str]]:
    """The person's synced projects, or their sections with the project they belong to (ADR-0170)."""
    from django.utils.translation import gettext

    from ..models import RawRecord

    rows = []
    for p in RawRecord.objects.filter(
        subject_id=conn.subject_id, source="todoist", data_type="projects", deleted_at__isnull=True
    ).values_list("payload", flat=True):
        if isinstance(p, dict) and p.get("id") and bool(p.get("section")) == sections:
            rows.append((str(p["id"]), str(p.get("name") or ""), str(p.get("project") or "")))
    rows.sort(key=lambda c: c[1].lower())
    first = ("", gettext("No section") if sections else gettext("Not chosen"), "")
    return [first, *rows]


class TodoistAdapter(TaskService):
    source = "todoist"
    label = "Todoist"
    summary = _("Tasks: how much is open, overdue and done; %(brand)s can add tasks you confirm")
    version = "1"
    base_url = "https://api.todoist.com/api/v1"
    credential_fields = {"api_key": _("Todoist API token (Settings, Integrations, Developer)")}
    # how kindly's tasks are made there (ADR-0170); the project stays the target above (ADR-0091)
    write_fields = (
        Field("project", _("Project"), choices=lambda conn: _places(conn, False), target=True),
        Field("section", _("Section"), choices=lambda conn: _places(conn, True), parent="project"),
        Field("priority", _("Priority"), choices=priorities(("4", "3", "2", "1"))),
        Field("label", _("Label"), "text", help=_("A word that marks these tasks there, e.g. health; empty: none.")),
        Field("at", _("Time on the due date"), "time", help=_("Empty: the whole day.")),
        Field("reminder", _("Reminder"), choices=REMINDERS, help=_("Needs a time and a Todoist plan with reminders.")),
    )
    target_type = "projects"
    target_word = _("project")
    rate_limit = (300, 60.0)
    data_types = {
        "projects": DataType(
            "projects",
            _("Projects"),
            Capabilities(full_list=True),
            domains=("stress",),
            description=_("The names of your projects, so you can choose where %(brand)s's tasks go."),
        ),
        "tasks": DataType(
            "tasks", _("Open tasks"), Capabilities(full_list=True), domains=("stress",), description=OPEN_DESC
        ),
        "completed": DataType(
            "completed",
            _("Completed tasks"),
            Capabilities(time_window=timedelta(days=30)),
            domains=("stress",),
            description=DONE_DESC,
            overlap=timedelta(days=1),
        ),
        "daily": DataType(
            "daily",
            _("Daily count"),
            Capabilities(full_list=True),
            domains=("stress",),
            description=DAILY_DESC,
            listed_back=timedelta(0),
        ),
    }

    def auth_header(self, key: str) -> dict:
        return {"Authorization": f"Bearer {key}"}

    def verify(self, credentials: dict) -> AccountInfo:
        user = self.request(credentials, "GET", "/user")
        if not user.get("id"):
            raise InvalidResponse(gettext_noop("invalid page"))
        return AccountInfo(external_id=str(user["id"]))

    def _page(self, credentials, path, cursor, params=None, field="results"):
        data = self.request(
            credentials, "GET", path, {**(params or {}), "limit": PAGE, **({"cursor": cursor} if cursor else {})}
        )
        items = data.get(field)
        if not isinstance(items, list) or not all(isinstance(i, dict) for i in items):
            raise InvalidResponse(gettext_noop("invalid page"))
        return items, data.get("next_cursor")

    def open_tasks(self, credentials: dict) -> list[dict]:
        found, cursor = [], None
        for _round in range(100):
            items, cursor = self._page(credentials, "/tasks", cursor)
            found += [_kept(t) for t in items if not t.get("checked") and not t.get("is_deleted")]
            if not cursor:
                return found
        raise InvalidResponse(gettext_noop("the source returned too many pages"))

    def fetch(self, credentials: dict, request: FetchRequest) -> Page:
        kind = request.data_type
        if kind == "daily":
            return self.daily(credentials)
        if kind == "projects":
            # the projects, then their sections (cursor "s:…"), so the person can choose both (ADR-0170)
            cursor = request.cursor
            if isinstance(cursor, str) and cursor.startswith("s:"):
                items, nxt = self._page(credentials, "/sections", cursor[2:] or None)
                records = [
                    Record(
                        key=f"section:{x['id']}",
                        payload={
                            "id": str(x["id"]),
                            "name": str(x.get("name", ""))[:120],
                            "project": str(x.get("project_id") or ""),
                            "section": True,
                        },
                    )
                    for x in items
                    if x.get("id")
                ]
                return Page(records=records, cursor=f"s:{nxt}" if nxt else None, has_more=bool(nxt))
            items, nxt = self._page(credentials, "/projects", cursor)
            return Page(
                records=[
                    Record(
                        key=str(p["id"]),
                        payload={
                            "id": str(p["id"]),
                            "name": str(p.get("name", ""))[:120],
                            "inbox": bool(p.get("inbox_project")),
                        },
                    )
                    for p in items
                    if p.get("id")
                ],
                cursor=nxt or "s:",
                has_more=True,
            )
        if kind == "tasks":
            items, cursor = self._page(credentials, "/tasks", request.cursor)
            return Page(
                records=[
                    Record(
                        key=str(t["id"]),
                        payload=_titled(_kept(t), t, request),
                        occurred_at=parse_datetime(t.get("added_at") or ""),
                    )
                    for t in items
                    if t.get("id") and not t.get("checked") and not t.get("is_deleted")
                ],
                cursor=cursor,
                has_more=bool(cursor),
            )
        if kind == "completed":
            params = {"since": request.start.isoformat(), "until": request.end.isoformat()}
            items, cursor = self._page(
                credentials, "/tasks/completed/by_completion_date", request.cursor, params, "items"
            )
            records = []
            for t in items:
                done = parse_datetime(t.get("completed_at") or "")
                if not t.get("id") or done is None:
                    continue
                records.append(
                    Record(
                        key=f"{t['id']}@{done.isoformat()}",
                        occurred_at=done,
                        payload={
                            "id": str(t["id"]),
                            "completed_at": done.isoformat(),
                            "project": str(t.get("project_id") or ""),
                        },
                    )
                )
            return Page(records=records, cursor=cursor, has_more=bool(cursor))
        raise InvalidResponse(gettext_noop("this data type is no longer available"))

    def _how(self, body: dict, settings: dict | None) -> dict:
        settings = settings or {}
        if settings.get("priority"):
            body["priority"] = int(settings["priority"])
        if settings.get("label"):
            body["labels"] = [settings["label"]]
        return body

    def create_task(self, credentials, target, title, due, settings: dict | None = None):
        settings = settings or {}
        body = self._how({"content": title, "project_id": target}, settings)
        if settings.get("section"):
            body["section_id"] = settings["section"]
        at = settings.get("at") if due is not None else ""
        if due is not None:
            if at:
                body["due_datetime"] = f"{due.isoformat()}T{at}:00"  # floating: the person's own time
            else:
                body["due_date"] = due.isoformat()
        task = self.request(credentials, "POST", "/tasks", body=body, retry=False)
        if not task.get("id"):
            raise InvalidResponse(gettext_noop("invalid page"))
        found = {"id": str(task["id"]), "url": f"https://app.todoist.com/app/task/{task['id']}"}
        if at and settings.get("reminder"):
            try:  # reminders depend on the Todoist plan (403 PREMIUM_ONLY): the task stays without one
                self.request(
                    credentials,
                    "POST",
                    "/reminders",
                    body={
                        "task_id": found["id"],
                        "reminder_type": "relative",
                        "minute_offset": int(settings["reminder"]),
                    },
                    retry=False,
                )
                found["reminder"] = True
            except SourceError:
                found["reminder"] = False
        return found

    # two ways with kindly's plan (ADR-0139)
    links = True
    link_data_type = "completed"

    def create_recurring(self, credentials, target, title, weekdays, at, start, settings: dict | None = None):
        every = (
            "every day"
            if not weekdays or len(set(weekdays)) == 7
            else "every " + ", ".join(DAYS[d] for d in sorted(set(weekdays)))
        )
        if at:
            every += f" at {at}"
        body = self._how({"content": title, "project_id": target, "due_string": every, "due_lang": "en"}, settings)
        task = self.request(credentials, "POST", "/tasks", body=body, retry=False)
        if not task.get("id"):
            raise InvalidResponse(gettext_noop("invalid page"))
        return {"id": str(task["id"]), "url": f"https://app.todoist.com/app/task/{task['id']}"}

    def complete(self, credentials, ident, day):
        """Closing a recurring task moves it to its next day (Todoist API v1, tasks/close)."""
        self.request(credentials, "POST", f"/tasks/{ident}/close", retry=False, accept=(200, 204))
        return {"ok": True}

    def done_days(self, payloads, ident):
        from datetime import datetime
        from zoneinfo import ZoneInfo

        from django.conf import settings

        local = ZoneInfo(settings.TIME_ZONE)
        found = set()
        for p in payloads:
            if p.get("id") == ident and p.get("completed_at"):
                try:
                    found.add(datetime.fromisoformat(p["completed_at"]).astimezone(local).date().isoformat())
                except ValueError:
                    continue
        return found
