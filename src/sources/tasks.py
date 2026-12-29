"""
Task services (ADR-0091): Todoist and ClickUp with the person's personal key.

Read: kindly keeps the structure of tasks, not their text; only the title of open tasks in a space or project the
person chose for the tasks widget, encrypted (ADR-0177), and the assistant never reads it. Per open task
the due date, priority and project or list; per completed task when it was
done; once a day how many tasks are open and overdue. From that the values
"tasks done", "tasks open" and "tasks overdue" per day, for hints on stress
and time management. Titles and descriptions are not stored: they are often
about work or other people, and the assistant must not read text others
could have written into a shared list.

Write: only after the person pressed the button under a proposal of the
assistant (or of kindly), and only into the one project or list the person
chose for kindly on the source's page (``SourceConnection.options
["target"]``). The worker creates the task (``sources.actions``); the
assistant itself never writes.

A personal key gives full access to the account; the limits above are
kindly's own.
"""

from __future__ import annotations

import logging
import re
import time
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

import httpx
from django.conf import settings
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.utils.translation import gettext_noop

from core import net

from .adapters import (
    Adapter,
    AuthError,
    InvalidResponse,
    Page,
    RateLimited,
    Record,
    TransientError,
    parse_retry_after,
)

logger = logging.getLogger("kindly.worker")
logging.getLogger("httpx").setLevel(logging.WARNING)

TIMEOUT = httpx.Timeout(20.0)
RETRY_DELAYS = (1.0, 3.0)
MAX_TITLE = 120
MAX_DAYS_AHEAD = 90
TITLE_FORBIDDEN = re.compile(r"https?:|www\.|@|[<>{}`\[\]|\\]|\.(com|org|net|io|de|ai)\b", re.IGNORECASE)

OPEN_DESC = _("Your open tasks without their text: due date, priority and list, to count what is open and overdue.")
DONE_DESC = _("When you completed tasks (without their text), to count what you get done per day.")
DAILY_DESC = _("Once a day: how many tasks are open and overdue.")


def local_today() -> date:
    return timezone.localtime(timezone.now(), ZoneInfo(settings.TIME_ZONE)).date()


def due_day(value) -> date | None:
    """The day a due date or date-time string falls on."""
    if not isinstance(value, str) or len(value) < 10:
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def title_ok(title) -> bool:
    t = title.strip() if isinstance(title, str) else ""
    return 3 <= len(t) <= MAX_TITLE and not TITLE_FORBIDDEN.search(t) and "\n" not in t


TITLE_PLACES = "title_places"  # options: the spaces or projects whose open tasks keep their title (ADR-0177)
MAX_SHOWN_TITLE = 200


def title_box(request, source: str, task_id: str, place: str, title) -> dict | None:
    """A task's title, encrypted, when the person chose its space or project for the tasks widget (ADR-0177, Ben
    2026-12-13: "A"); else None, and nothing of the title is kept."""
    from core import notes

    places = set((request.options or {}).get(TITLE_PLACES) or [])
    if not place or place not in places or request.subject_id is None or not isinstance(title, str) or not title:
        return None
    return notes.encrypt_stable(
        {"t": title.strip()[:MAX_SHOWN_TITLE]}, subject_id=request.subject_id, ref=title_ref(source, task_id)
    )


def title_ref(source: str, task_id: str) -> str:
    return f"task-title:{source}:{task_id}"


def daily_record(open_tasks: list[dict]) -> Record:
    """Today's count of open and overdue tasks, one record per day."""
    today = local_today()
    overdue = sum(1 for t in open_tasks if (d := due_day(t.get("due"))) is not None and d < today)
    due_today = sum(1 for t in open_tasks if due_day(t.get("due")) == today)
    at = datetime.combine(today, datetime.min.time(), ZoneInfo(settings.TIME_ZONE)).astimezone(UTC)
    return Record(
        key=today.isoformat(),
        occurred_at=at,
        payload={"date": today.isoformat(), "open": len(open_tasks), "overdue": overdue, "due_today": due_today},
    )


class TaskService(Adapter):
    """Common HTTP handling of the task services."""

    base_url = ""
    # what the person chooses kindly's tasks go to: data type of the choices, and its word
    target_type = ""
    target_word = _("list")

    def __init__(self, transport: httpx.BaseTransport | None = None, sleep=time.sleep):
        super().__init__()
        self._client = net.client(
            base_url=self.base_url,
            timeout=TIMEOUT,
            transport=transport,
            headers={"Accept": "application/json", "User-Agent": "kindly/1"},
        )
        self._sleep = sleep

    def auth_header(self, key: str) -> dict:
        raise NotImplementedError

    def request(self, credentials: dict, method: str, path: str, params=None, body=None, retry=True, accept=(200, 201)):
        key = str(credentials.get("api_key", "")).strip()
        if not key:
            raise AuthError(gettext_noop("no key stored"))
        attempts = len(RETRY_DELAYS) + 1 if retry else 1
        error: Exception = TransientError(gettext_noop("the source could not be reached"))
        for attempt in range(attempts):
            self.throttle()
            try:
                response = self._client.request(method, path, params=params, json=body, headers=self.auth_header(key))
            except httpx.TransportError:
                error = TransientError(gettext_noop("the source could not be reached"))
            else:
                if response.status_code in (401, 403):
                    raise AuthError(
                        gettext_noop("the key was rejected by the source"), detail=f"HTTP {response.status_code}"
                    )
                if response.status_code == 429:
                    raise RateLimited(retry_after=parse_retry_after(response.headers.get("Retry-After")))
                if response.status_code >= 500:
                    error = TransientError(
                        gettext_noop("the source reported a temporary problem"), detail=f"HTTP {response.status_code}"
                    )
                elif response.status_code not in accept:
                    raise InvalidResponse(
                        gettext_noop("the source answered with an unexpected status"),
                        detail=f"HTTP {response.status_code}",
                    )
                elif not response.content:  # 204, or an answer without a body (closing a task)
                    return {"status": response.status_code}
                else:
                    try:
                        data = response.json()
                    except ValueError:
                        raise InvalidResponse(gettext_noop("the source did not answer with JSON")) from None
                    if isinstance(data, list):
                        return {"data": data}  # some services answer with a bare list
                    if not isinstance(data, dict):
                        raise InvalidResponse(gettext_noop("invalid page"))
                    return data
            if attempt < attempts - 1:
                self._sleep(RETRY_DELAYS[attempt])
        raise error

    def daily(self, credentials: dict) -> Page:
        return Page(records=[daily_record(self.open_tasks(credentials))])

    def open_tasks(self, credentials: dict) -> list[dict]:
        """All open tasks of the person as kept payloads."""
        raise NotImplementedError

    def create_task(
        self, credentials: dict, target: str, title: str, due: date | None, settings: dict | None = None
    ) -> dict:
        """Create one task; returns {"id", "url"}. Only called by sources.actions. ``settings``: the person's
        settings for kindly's entries there (sources.write_settings, ADR-0170)."""
        raise NotImplementedError

    # Two ways with kindly's plan (ADR-0139): a recurring task or habit, ticked off on both sides.
    links = False

    def create_recurring(
        self,
        credentials: dict,
        target: str | None,
        title: str,
        weekdays: list[int],
        at: str | None,
        start: date,
        settings: dict | None = None,
    ) -> dict:
        """Create a recurring task or habit for a task of kindly's plan; returns {"id"}."""
        raise NotImplementedError

    def complete(self, credentials: dict, ident: str, day: date) -> dict:
        """Mark it done for ``day`` (ticked in kindly)."""
        raise NotImplementedError

    def done_days(self, payloads: list[dict], ident: str) -> set[str]:
        """The days it was done there, from the synced raw records (ISO dates)."""
        raise NotImplementedError
