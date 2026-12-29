"""
Habitify with the person's API key (ADR-0092). API v2:
https://docs.habitify.me (OpenAPI: static.habitify.me/habitify_apidocsv2_*.json).
The API needs Habitify Pro.

* habits: the list of habits (name, good or bad, goal and unit, areas).
  Names are the person's own; description, reminders and icons are not kept.
* journal: per day and habit whether it was completed, skipped, failed or is
  still in progress, with progress and streak. Habitify has no history of
  changes: the last days are fetched again (overlap) to catch corrections.

Habitify does not say which account a key belongs to, and a new key replaces
the old one; so the account cannot be checked when the key changes.
Notes (text, mood, photos) are not fetched.
"""

from __future__ import annotations

from datetime import date, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils.translation import gettext_lazy as _
from django.utils.translation import gettext_noop

from ..adapters import AccountInfo, Capabilities, DataType, FetchRequest, InvalidResponse, Page, Record
from ..tasks import TaskService
from ..write_settings import Field

STATUSES = ("completed", "skipped", "failed", "inprogress")
PAGE = 100


def _habit(h: dict) -> dict:
    goal = next((g for g in h.get("goals") or [] if isinstance(g, dict) and g.get("isActive", True)), None)
    return {
        "id": str(h.get("id", "")),
        "name": str(h.get("name") or "")[:120],
        "type": h.get("type"),
        "archived": bool(h.get("isArchived")),
        "start": h.get("startDate"),
        "goal": {k: goal.get(k) for k in ("periodicity", "value", "unit")} if goal else None,
        "unit_name": str(h.get("customUnitName") or "")[:40],
        "areas": [str(a.get("name") or "")[:60] for a in h.get("areas") or [] if isinstance(a, dict)],
        "area_ids": [str(a.get("id")) for a in h.get("areas") or [] if isinstance(a, dict) and a.get("id")],
    }


def _areas(conn) -> list[tuple[str, str]]:
    """The areas of the person's synced habits (Habitify names them per habit)."""
    from ..models import RawRecord

    found = {}
    for p in RawRecord.objects.filter(
        subject_id=conn.subject_id, source="habitify", data_type="habits", deleted_at__isnull=True
    ).values_list("payload", flat=True):
        if isinstance(p, dict):
            found.update(zip(p.get("area_ids") or [], p.get("areas") or [], strict=False))
    from django.utils.translation import gettext

    return [("", gettext("No area")), *sorted(found.items(), key=lambda a: a[1].lower())]


class HabitifyAdapter(TaskService):
    source = "habitify"
    label = "Habitify"
    summary = _("Habits: what you kept, skipped or missed each day")
    version = "1"
    base_url = "https://api.habitify.me/v2"
    credential_fields = {"api_key": _("Habitify API key (app: Settings, API; requires Habitify Pro)")}
    rate_limit = (400, 60.0)  # Habitify allows 500 per minute and account
    data_types = {
        "habits": DataType(
            "habits",
            _("Habits"),
            Capabilities(full_list=True),
            domains=("habits",),
            description=_("Your habits: name, good or bad habit, goal and unit, areas."),
        ),
        "journal": DataType(
            "journal",
            _("Daily journal"),
            Capabilities(time_window=timedelta(days=1)),
            domains=("habits",),
            overlap=timedelta(days=3),
            requires=("habits",),
            description=_("Per day and habit: completed, skipped, missed or in progress, with progress."),
        ),
    }

    def auth_header(self, key: str) -> dict:
        return {"X-API-Key": key}

    def verify(self, credentials: dict) -> AccountInfo:
        self.request(credentials, "GET", "/habits", {"limit": 1})
        return AccountInfo(external_id="habitify")

    def fetch(self, credentials: dict, request: FetchRequest) -> Page:
        if request.data_type == "habits":
            offset = int(request.cursor or 0)
            data = self.request(credentials, "GET", "/habits", {"limit": PAGE, "offset": offset, "archived": "false"})
            items = data.get("data")
            if not isinstance(items, list) or not all(isinstance(h, dict) for h in items):
                raise InvalidResponse(gettext_noop("invalid page"))
            total = (data.get("pagination") or {}).get("total")
            more = isinstance(total, int) and offset + len(items) < total and bool(items)
            return Page(
                records=[Record(key=str(h["id"]), payload=_habit(h)) for h in items if h.get("id")],
                cursor=offset + len(items) if more else None,
                has_more=more,
            )
        if request.data_type == "journal":
            local = ZoneInfo(settings.TIME_ZONE)
            first = request.start.astimezone(local).date()
            last = request.end.astimezone(local).date()
            records = []
            for i in range((last - first).days + 1):
                records += self._journal(credentials, first + timedelta(days=i))
            return Page(records=records)
        raise InvalidResponse(gettext_noop("this data type is no longer available"))

    def _journal(self, credentials, day: date) -> list[Record]:
        from datetime import datetime

        data = self.request(credentials, "GET", "/habits/journal", {"date": day.isoformat()})
        items = data.get("data")
        if not isinstance(items, list):
            raise InvalidResponse(gettext_noop("invalid page"))
        at = datetime.combine(day, datetime.min.time(), ZoneInfo(settings.TIME_ZONE))
        records = []
        for h in items:
            if not isinstance(h, dict) or not h.get("id") or h.get("status") not in STATUSES:
                continue
            progress = h.get("progress") if isinstance(h.get("progress"), dict) else {}
            streak = h.get("currentStreak") if isinstance(h.get("currentStreak"), dict) else {}
            records.append(
                Record(
                    key=f"{day.isoformat()}|{h['id']}",
                    occurred_at=at,
                    payload={
                        "date": day.isoformat(),
                        "habit": str(h["id"]),
                        "status": h["status"],
                        "type": h.get("type"),
                        "current": progress.get("current"),
                        "target": progress.get("target"),
                        "unit": progress.get("unit"),
                        "periodicity": progress.get("periodicity"),
                        "streak": streak.get("length"),
                    },
                )
            )
        return records

    # two ways with kindly's plan (ADR-0139)
    links = True
    link_data_type = "journal"

    # how kindly's habits are made there (ADR-0170); Habitify's times of day cannot be listed by its API
    write_fields = (
        Field("area", _("Area"), choices=_areas, help=_("The areas of your habits, as of the last fetch.")),
        Field("remind", _("Reminder at"), "time", help=_("Empty: no reminder.")),
    )

    def create_habit(self, credentials, title, weekdays, start, settings: dict | None = None):
        """A good habit the person confirmed (ADR-0170), with the area and reminder of their settings."""
        return self.create_recurring(credentials, None, title, weekdays, None, start, settings)

    def create_recurring(self, credentials, target, title, weekdays, at, start, settings: dict | None = None):
        """A good habit on the plan's weekdays (Habitify counts Sunday as 0 here, kindly Monday as 0)."""
        how = settings or {}
        days = sorted({(d + 1) % 7 for d in weekdays})
        occurrence = {"type": "daily"} if not days or len(days) == 7 else {"type": "weekDays", "days": days}
        body = {"name": title, "type": "good", "occurrence": occurrence, "startDate": start.isoformat()}
        if how.get("area"):
            body["areaIds"] = [how["area"]]
        remind = how.get("remind") or at
        if remind:
            hour, minute = (int(x) for x in str(remind).split(":")[:2])
            body["reminders"] = {"timeTriggers": [{"time": {"hour": hour, "minute": minute}}]}
        found = self.request(credentials, "POST", "/habits", body=body, retry=False)
        habit = found.get("data") if isinstance(found.get("data"), dict) else found
        if not habit.get("id"):
            raise InvalidResponse(gettext_noop("invalid page"))
        return {"id": str(habit["id"])}

    def complete(self, credentials, ident, day):
        """409: there is already an entry for that day, which is fine."""
        self.request(
            credentials,
            "POST",
            f"/habits/{ident}/logs/complete",
            body={"targetDate": day.isoformat()},
            retry=False,
            accept=(200, 201, 204, 409),
        )
        return {"ok": True}

    def done_days(self, payloads, ident):
        return {
            p["date"] for p in payloads if p.get("habit") == ident and p.get("status") == "completed" and p.get("date")
        }
