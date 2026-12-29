"""
ClickUp with the person's personal key (ADR-0091; sources/tasks.py).
API: https://developer.clickup.com/reference (v2). Only tasks assigned to
the person count: a workspace is often shared with colleagues.
Timestamps are Unix milliseconds, as strings.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils.translation import gettext_lazy as _
from django.utils.translation import gettext_noop

from ..adapters import AccountInfo, Capabilities, DataType, FetchRequest, InvalidResponse, Page, Record
from ..tasks import DAILY_DESC, DONE_DESC, OPEN_DESC, TaskService
from ..write_settings import Field, priorities


def _moment(ms) -> datetime | None:
    try:
        return datetime.fromtimestamp(int(ms) / 1000, UTC)
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _kept(task: dict) -> dict:
    due = _moment(task.get("due_date"))
    priority = task.get("priority")
    if isinstance(priority, dict):
        priority = priority.get("priority")
    added = _moment(task.get("date_created"))
    return {
        "id": str(task.get("id", "")),
        "list": str((task.get("list") or {}).get("id") or ""),
        "due": due.astimezone(ZoneInfo(settings.TIME_ZONE)).date().isoformat() if due else None,
        "priority": str(priority) if priority else None,
        "added_at": added.isoformat() if added else None,
        "subtask": bool(task.get("parent")),
        "space": str((task.get("space") or {}).get("id") or ""),
    }


def _titled(kept: dict, task: dict, request) -> dict:
    """With the title, encrypted, if its space is chosen for the tasks widget (ADR-0177)."""
    from ..tasks import title_box

    box = title_box(request, "clickup", kept["id"], kept["space"], task.get("name"))
    return {**kept, "title": box} if box else kept


def _levels(conn, level: str) -> list[tuple[str, str, str]]:
    """(value, name, value above) of one level of the person's synced lists (ADR-0170). A list outside a folder
    lies in the space itself: its folder is "space:<id>", shown as "no folder"."""
    from django.utils.translation import gettext

    from ..models import RawRecord

    found: dict[str, tuple[str, str, str]] = {}
    for p in RawRecord.objects.filter(
        subject_id=conn.subject_id, source="clickup", data_type="lists", deleted_at__isnull=True
    ).values_list("payload", flat=True):
        if not isinstance(p, dict) or not p.get("id"):
            continue
        team, space = str(p.get("team") or ""), str(p.get("space") or "")
        folder = str(p.get("folder") or "") or f"space:{space}"
        if level == "workspace" and team:
            found[team] = (team, str(p.get("team_name") or team), "")
        elif level == "space" and space:
            found[space] = (space, str(p.get("space_name") or space), team)
        elif level == "folder" and space:
            found[folder] = (folder, str(p.get("folder_name") or "") or gettext("No folder"), space)
        elif level == "list":
            found[str(p["id"])] = (str(p["id"]), str(p.get("list_name") or p.get("name") or ""), folder)
    rows = sorted(found.values(), key=lambda c: c[1].lower())
    return [("", gettext("Not chosen"), ""), *rows] if level == "list" else rows


class ClickUpAdapter(TaskService):
    source = "clickup"
    label = "ClickUp"
    summary = _("Tasks: how much is open, overdue and done; %(brand)s can add tasks you confirm")
    version = "1"
    base_url = "https://api.clickup.com/api/v2"
    credential_fields = {"api_key": _("ClickUp personal API token (Settings, Apps, API Token)")}
    # how kindly's tasks are made there (ADR-0170); the list stays the target above (ADR-0091)
    write_fields = (
        Field("workspace", _("Workspace"), choices=lambda conn: _levels(conn, "workspace")),
        Field("space", _("Space"), choices=lambda conn: _levels(conn, "space"), parent="workspace"),
        Field("folder", _("Folder (project)"), choices=lambda conn: _levels(conn, "folder"), parent="space"),
        Field("list", _("List"), choices=lambda conn: _levels(conn, "list"), parent="folder", target=True),
        Field("priority", _("Priority"), choices=priorities(("1", "2", "3", "4"))),
        Field("tag", _("Tag"), "text", help=_("A word that marks these tasks there, e.g. health; empty: none.")),
        Field("at", _("Time on the due date"), "time", help=_("Empty: the whole day.")),
    )
    target_type = "lists"
    target_word = _("list")
    rate_limit = (90, 60.0)  # ClickUp allows 100 per minute and key on most plans
    data_types = {
        "lists": DataType(
            "lists",
            _("Lists"),
            Capabilities(full_list=True),
            domains=("stress",),
            description=_("The names of your lists, so you can choose where %(brand)s's tasks go."),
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
        return {"Authorization": key}

    def _user(self, credentials) -> str:
        user = self.request(credentials, "GET", "/user").get("user")
        if not isinstance(user, dict) or not user.get("id"):
            raise InvalidResponse(gettext_noop("invalid page"))
        return str(user["id"])

    def _teams(self, credentials) -> list[str]:
        return list(self._team_names(credentials))

    def _team_names(self, credentials) -> dict[str, str]:
        """The workspaces (ClickUp calls them teams in its API): id -> name."""
        teams = self.request(credentials, "GET", "/team").get("teams")
        if not isinstance(teams, list):
            raise InvalidResponse(gettext_noop("invalid page"))
        return {str(t["id"]): str(t.get("name") or "") for t in teams if isinstance(t, dict) and t.get("id")}

    def verify(self, credentials: dict) -> AccountInfo:
        return AccountInfo(external_id=self._user(credentials))

    def _start(self, credentials, cursor) -> dict:
        if isinstance(cursor, dict) and "teams" in cursor:
            return cursor
        teams = self._team_names(credentials)
        return {"user": self._user(credentials), "teams": list(teams), "names": teams, "t": 0, "page": 0}

    def _tasks_page(self, credentials, cursor, extra: dict) -> tuple[list[dict], dict | None]:
        """One page of the person's tasks in one workspace; the cursor walks through the workspaces."""
        c = self._start(credentials, cursor)
        if c["t"] >= len(c["teams"]):
            return [], None
        params = {"page": c["page"], "subtasks": "true", "assignees[]": c["user"], **extra}
        data = self.request(credentials, "GET", f"/team/{c['teams'][c['t']]}/task", params)
        tasks = data.get("tasks")
        if not isinstance(tasks, list) or not all(isinstance(t, dict) for t in tasks):
            raise InvalidResponse(gettext_noop("invalid page"))
        if data.get("last_page") is False or len(tasks) >= 100:
            nxt = {**c, "page": c["page"] + 1}
        else:
            nxt = {**c, "t": c["t"] + 1, "page": 0}
        return tasks, (nxt if nxt["t"] < len(c["teams"]) else None)

    def open_tasks(self, credentials: dict) -> list[dict]:
        found, cursor = [], None
        for _round in range(500):
            tasks, cursor = self._tasks_page(credentials, cursor, {})
            found += [_kept(t) for t in tasks if (t.get("status") or {}).get("type") not in ("closed", "done")]
            if cursor is None:
                return found
        raise InvalidResponse(gettext_noop("the source returned too many pages"))

    def _lists(self, credentials, cursor) -> Page:
        c = self._start(credentials, cursor)
        if c["t"] >= len(c["teams"]):
            return Page(records=[])
        records = []
        team = c["teams"][c["t"]]
        team_name = c.get("names", {}).get(team) or ""
        spaces = self.request(credentials, "GET", f"/team/{team}/space", {"archived": "false"}).get("spaces") or []
        for space in spaces:
            if not isinstance(space, dict) or not space.get("id"):
                continue
            lists = list(
                self.request(credentials, "GET", f"/space/{space['id']}/list", {"archived": "false"}).get("lists") or []
            )
            for folder in (
                self.request(credentials, "GET", f"/space/{space['id']}/folder", {"archived": "false"}).get("folders")
                or []
            ):
                if isinstance(folder, dict):
                    lists += [
                        {**item, "_folder": folder.get("name", ""), "_folder_id": str(folder.get("id") or "")}
                        for item in folder.get("lists") or []
                        if isinstance(item, dict)
                    ]
            for item in lists:
                if isinstance(item, dict) and item.get("id"):
                    where = " / ".join(str(x) for x in (space.get("name"), item.get("_folder")) if x)
                    records.append(
                        Record(
                            key=str(item["id"]),
                            payload={
                                "id": str(item["id"]),
                                "name": f"{where} / {item.get('name', '')}"[:160]
                                if where
                                else str(item.get("name", ""))[:120],
                                # where it lies, for choosing step by step (ADR-0170)
                                "list_name": str(item.get("name", ""))[:120],
                                "team": team,
                                "team_name": team_name[:120],
                                "space": str(space["id"]),
                                "space_name": str(space.get("name") or "")[:120],
                                "folder": item.get("_folder_id") or "",
                                "folder_name": str(item.get("_folder") or "")[:120],
                            },
                        )
                    )
        nxt = {**c, "t": c["t"] + 1}
        return Page(
            records=records, cursor=nxt if nxt["t"] < len(c["teams"]) else None, has_more=nxt["t"] < len(c["teams"])
        )

    def fetch(self, credentials: dict, request: FetchRequest) -> Page:
        kind = request.data_type
        if kind == "daily":
            return self.daily(credentials)
        if kind == "lists":
            return self._lists(credentials, request.cursor)
        if kind == "tasks":
            tasks, cursor = self._tasks_page(credentials, request.cursor, {})
            return Page(
                records=[
                    Record(
                        key=str(t["id"]),
                        payload=_titled(_kept(t), t, request),
                        occurred_at=_moment(t.get("date_created")),
                    )
                    for t in tasks
                    if t.get("id") and (t.get("status") or {}).get("type") not in ("closed", "done")
                ],
                cursor=cursor,
                has_more=cursor is not None,
            )
        if kind == "completed":
            extra = {
                "include_closed": "true",
                "date_done_gt": int(request.start.timestamp() * 1000),
                "date_done_lt": int(request.end.timestamp() * 1000),
            }
            tasks, cursor = self._tasks_page(credentials, request.cursor, extra)
            records = []
            for t in tasks:
                done = _moment(t.get("date_done") or t.get("date_closed"))
                if t.get("id") and done is not None and request.start <= done < request.end:
                    records.append(
                        Record(
                            key=f"{t['id']}@{done.isoformat()}",
                            occurred_at=done,
                            payload={
                                "id": str(t["id"]),
                                "completed_at": done.isoformat(),
                                "list": str((t.get("list") or {}).get("id") or ""),
                            },
                        )
                    )
            return Page(records=records, cursor=cursor, has_more=cursor is not None)
        raise InvalidResponse(gettext_noop("this data type is no longer available"))

    def create_task(self, credentials, target, title, due, options: dict | None = None):
        how = options or {}
        body = {"name": title, "assignees": [int(self._user(credentials))]}
        if how.get("priority"):
            body["priority"] = int(how["priority"])
        if how.get("tag"):
            body["tags"] = [how["tag"]]
        if due is not None:
            local = ZoneInfo(settings.TIME_ZONE)
            if how.get("at"):
                hour, minute = (int(x) for x in how["at"].split(":"))
                at = datetime.combine(due, datetime.min.time(), local).replace(hour=hour, minute=minute)
                body.update(due_date=int(at.timestamp() * 1000), due_date_time=True)
            else:
                noon = datetime.combine(due, datetime.min.time(), local) + timedelta(hours=12)
                body.update(due_date=int(noon.timestamp() * 1000), due_date_time=False)
        task = self.request(credentials, "POST", f"/list/{target}/task", body=body, retry=False)
        if not task.get("id"):
            raise InvalidResponse(gettext_noop("invalid page"))
        return {"id": str(task["id"]), "url": str(task.get("url") or f"https://app.clickup.com/t/{task['id']}")}
