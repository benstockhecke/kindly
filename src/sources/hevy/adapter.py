"""
Hevy adapter (strength training), official API with the personal key of a
Hevy Pro account. Findings: docs/quellen/hevy.md; API: developers.hevy.com.

Data types and how they are synchronised:

* workouts: change feed ``/v1/workouts/events?since=`` with explicit
  deletion events. The first run starts at the chosen initial depth.
* routines, routine_folders, exercise_templates, body_measurements: no
  feed, only complete lists (deletions are noticed by absence).

Records are stored exactly as Hevy delivers them (one workout = one record,
exercises and sets included). Hevy does not say in which time zone a workout
took place, so ``occurred_tz`` stays empty.

Rate limit: 1000 requests per 5 minutes per IP address, shared by all users
of this server; HTTP 429 comes without Retry-After, so we wait for the window.
"""

from __future__ import annotations

import logging
import time
from datetime import UTC, datetime, timedelta

import httpx
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.translation import gettext_lazy as _
from django.utils.translation import gettext_noop

from core import net

from ..adapters import (
    AccountInfo,
    Adapter,
    AuthError,
    Capabilities,
    DataType,
    FetchRequest,
    InvalidResponse,
    Page,
    RateLimited,
    Record,
    TransientError,
)

BASE_URL = "https://api.hevyapp.com"
TIMEOUT = httpx.Timeout(20.0)
# Feed positions are moved back by this much, in case an update is recorded
# at Hevy with a timestamp slightly before the moment we asked.
FEED_OVERLAP = timedelta(minutes=10)
# Temporary errors within one request: retry after 1 s and 3 s.
RETRY_DELAYS = (1.0, 3.0)

# Requests never carry personal data in the log (key is a header, not logged).
logging.getLogger("httpx").setLevel(logging.WARNING)

# data type -> (path, response field, max page size)
LISTS = {
    "routines": ("/v1/routines", "routines", 10),
    "routine_folders": ("/v1/routine_folders", "routine_folders", 10),
    "exercise_templates": ("/v1/exercise_templates", "exercise_templates", 100),
    "body_measurements": ("/v1/body_measurements", "body_measurements", 10),
}


def _iso(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _time(value) -> datetime | None:
    if not isinstance(value, str):
        return None
    parsed = parse_datetime(value)
    if parsed is None or timezone.is_naive(parsed):
        return None
    return parsed


class HevyAdapter(Adapter):
    source = "hevy"
    label = "Hevy"
    summary = _("App: strength training and body measurements")
    version = "1"
    credential_fields = {"api_key": _("Hevy API key (developers.hevy.com/api-key, requires Hevy Pro)")}
    data_types = {
        "workouts": DataType(
            "workouts",
            _("Workouts"),
            Capabilities(change_feed=True, full_list=True),
            domains=("training",),
            description=_(
                "Your strength trainings: exercises, sets, repetitions and weights; duration and volume per training."
            ),
        ),
        "routines": DataType(
            "routines",
            _("Routines"),
            Capabilities(full_list=True),
            domains=("training",),
            description=_("Your training plans in Hevy."),
        ),
        "routine_folders": DataType(
            "routine_folders",
            _("Routine folders"),
            Capabilities(full_list=True),
            domains=("training",),
            description=_("The folders your training plans are sorted into."),
        ),
        "exercise_templates": DataType(
            "exercise_templates",
            _("Exercise templates"),
            Capabilities(full_list=True),
            domains=("training",),
            description=_("Hevy's list of exercises, with your own."),
        ),
        "body_measurements": DataType(
            "body_measurements",
            _("Body measurements"),
            Capabilities(full_list=True),
            domains=("body",),
            description=_("Weight and body fat as you entered them in Hevy."),
        ),
    }
    # Below Hevy's 1000 per 5 minutes, leaving room for clock differences.
    rate_limit = (900, 300.0)

    def __init__(self, transport: httpx.BaseTransport | None = None, sleep=time.sleep, now=timezone.now):
        super().__init__()
        self._client = net.client(
            base_url=BASE_URL,
            timeout=TIMEOUT,
            transport=transport,
            headers={"Accept": "application/json", "User-Agent": "kindly/1"},
        )
        self._sleep, self._now = sleep, now

    # -- HTTP --

    def _get(self, credentials: dict, path: str, params: dict | None = None) -> dict:
        key = credentials.get("api_key", "")
        if not key:
            raise AuthError(gettext_noop("no key stored"))
        for attempt in range(len(RETRY_DELAYS) + 1):
            self.throttle()
            try:
                response = self._client.get(path, params=params, headers={"api-key": key})
            except httpx.TransportError:
                error = TransientError(gettext_noop("the source could not be reached"))
            else:
                if response.status_code in (401, 403):
                    raise AuthError(
                        gettext_noop("the key was rejected by the source"), detail=f"HTTP {response.status_code}"
                    )
                if response.status_code == 429:
                    # Fixed 5-minute window, no Retry-After header.
                    raise RateLimited(retry_after=300)
                if response.status_code >= 500:
                    error = TransientError(
                        gettext_noop("the source reported a temporary problem"), detail=f"HTTP {response.status_code}"
                    )
                elif response.status_code != 200:
                    raise InvalidResponse(
                        gettext_noop("the source answered with an unexpected status"),
                        detail=f"HTTP {response.status_code}",
                    )
                else:
                    try:
                        data = response.json()
                    except ValueError:
                        raise InvalidResponse(gettext_noop("the source did not answer with JSON")) from None
                    if not isinstance(data, dict):
                        raise InvalidResponse(gettext_noop("invalid page"))
                    return data
            if attempt < len(RETRY_DELAYS):
                self._sleep(RETRY_DELAYS[attempt])
        raise error

    # -- writing, only on the person's request (ADR-0056, ADR-0188) --

    def create_routine(self, credentials: dict, routine: dict) -> str:
        """Create a routine in the person's Hevy account. ``routine``: {"title", "notes", "folder_id",
        "exercises": [{"exercise_template_id", "rest_seconds", "note", "sets": [{"type", "reps", "rep_range",
        "weight_kg", "duration_seconds", "distance_meters"}]}]}. Returns its id."""
        data = self._send(credentials, "POST", "/v1/routines", {"routine": _routine_body(routine)})
        return _created_id(data, "routine")

    def update_routine(self, credentials: dict, routine_id: str, routine: dict) -> str:
        """Replace a routine of the person's (its exercises as a whole, as Hevy's PUT does)."""
        body = _routine_body(routine)
        data = self._send(credentials, "PUT", f"/v1/routines/{routine_id}", {"routine": body})
        return _created_id(data, "routine") or routine_id

    def create_workout(self, credentials: dict, workout: dict) -> str:
        """Log a workout the person did. ``workout``: {"title", "description", "start_time", "end_time" (UTC,
        ISO), "is_private", "exercises": [{"exercise_template_id", "note", "sets": [{..., "rpe"}]}]}."""
        body = {
            "title": workout["title"][:100],
            "description": (workout.get("description") or "")[:1000] or None,
            "start_time": workout["start_time"],
            "end_time": workout["end_time"],
            "is_private": bool(workout.get("is_private", True)),
            "exercises": [_exercise_body(e, workout=True) for e in workout["exercises"]],
        }
        data = self._send(credentials, "POST", "/v1/workouts", {"workout": body})
        return _created_id(data, "workout")

    def _send(self, credentials: dict, method: str, path: str, body: dict) -> dict:
        key = credentials.get("api_key", "")
        if not key:
            raise AuthError(gettext_noop("no key stored"))
        self.throttle()
        try:
            response = self._client.request(method, path, json=body, headers={"api-key": key})
        except httpx.TransportError:
            raise TransientError(gettext_noop("the source could not be reached")) from None
        try:
            data = response.json()
        except ValueError:
            data = None
        said = str(data.get("error") or "") if isinstance(data, dict) else ""  # only to tell a limit apart
        if response.status_code == 401:
            raise AuthError(gettext_noop("the key was rejected by the source"), detail="HTTP 401")
        if response.status_code == 403:
            if "limit" in said:
                raise InvalidResponse(gettext_noop("Hevy allows no more routines in this account"), detail="HTTP 403")
            raise AuthError(gettext_noop("the key was rejected by the source"), detail="HTTP 403")
        if response.status_code == 404:
            raise InvalidResponse(gettext_noop("this no longer exists in Hevy"), detail="HTTP 404")
        if response.status_code == 429:
            raise RateLimited(retry_after=300)
        if response.status_code >= 500:
            raise TransientError(
                gettext_noop("the source reported a temporary problem"), detail=f"HTTP {response.status_code}"
            )
        if response.status_code == 400:
            # never Hevy's own text as the detail: it may repeat what was sent (SourceError)
            raise InvalidResponse(gettext_noop("Hevy did not accept it"), detail="HTTP 400")
        if response.status_code not in (200, 201):
            raise InvalidResponse(
                gettext_noop("the source answered with an unexpected status"), detail=f"HTTP {response.status_code}"
            )
        if not isinstance(data, dict):
            raise InvalidResponse(gettext_noop("the source did not answer with JSON"))
        return data

    @staticmethod
    def _paging(data: dict, field: str) -> tuple[list, int, int]:
        items, page, page_count = data.get(field), data.get("page"), data.get("page_count")
        if not isinstance(items, list) or not isinstance(page, int) or not isinstance(page_count, int):
            raise InvalidResponse(gettext_noop("invalid page"))
        return items, page, page_count

    # -- Adapter interface --

    def verify(self, credentials: dict) -> AccountInfo:
        data = self._get(credentials, "/v1/user/info").get("data")
        if not isinstance(data, dict) or not isinstance(data.get("id"), str) or not data["id"]:
            raise InvalidResponse(gettext_noop("invalid page"))
        if data.get("is_pro") is False:
            raise AuthError(gettext_noop("the API requires Hevy Pro"))
        return AccountInfo(external_id=data["id"])

    def fetch(self, credentials: dict, request: FetchRequest) -> Page:
        if request.data_type == "workouts":
            return self._workout_events(credentials, request)
        if request.data_type in LISTS:
            return self._list(credentials, request.data_type, int(request.cursor or 1))
        raise InvalidResponse(gettext_noop("this data type is no longer available"))

    def _workout_events(self, credentials: dict, request: FetchRequest) -> Page:
        """
        Cursor (stored by the sync logic after every page):

        * {"since": T, "next_since": N, "page": p}: within a run, continue at page p.
        * {"since": T}: between runs; the next run asks for changes since T.

        At the end of a run the next position is the run's start minus
        FEED_OVERLAP, so nothing changed during the run is missed.
        """
        cursor = request.cursor if isinstance(request.cursor, dict) else {}
        if "page" in cursor:
            since, next_since, page = cursor["since"], cursor["next_since"], int(cursor["page"])
        else:
            start = request.since or (self._now() - timedelta(days=365))
            since = cursor.get("since") or _iso(start)
            next_since, page = _iso(self._now() - FEED_OVERLAP), 1

        data = self._get(credentials, "/v1/workouts/events", {"since": since, "page": page, "pageSize": 10})
        events, current, page_count = self._paging(data, "events")
        records = []
        for event in events:
            if not isinstance(event, dict):
                raise InvalidResponse(gettext_noop("invalid page"))
            if event.get("type") == "updated":
                workout = event.get("workout")
                if not isinstance(workout, dict) or not isinstance(workout.get("id"), str):
                    raise InvalidResponse(gettext_noop("invalid page"))
                records.append(
                    Record(
                        key=workout["id"],
                        payload=workout,
                        updated_at=_time(workout.get("updated_at")),
                        occurred_at=_time(workout.get("start_time")),
                    )
                )
            elif event.get("type") == "deleted":
                if not isinstance(event.get("id"), str):
                    raise InvalidResponse(gettext_noop("invalid page"))
                records.append(Record(key=event["id"], deleted=True))
            else:
                raise InvalidResponse(gettext_noop("unknown event type"))

        more = current < page_count
        if more:
            cursor = {"since": since, "next_since": next_since, "page": current + 1}
        else:
            cursor = {"since": next_since}
        return Page(records=records, cursor=cursor, has_more=more)

    def _list(self, credentials: dict, data_type: str, page: int) -> Page:
        path, field, size = LISTS[data_type]
        data = self._get(credentials, path, {"page": page, "pageSize": size})
        items, current, page_count = self._paging(data, field)
        records = []
        for item in items:
            if not isinstance(item, dict):
                raise InvalidResponse(gettext_noop("invalid page"))
            key = item.get("date") if data_type == "body_measurements" else item.get("id")
            if not isinstance(key, (str, int)) or isinstance(key, bool):
                raise InvalidResponse(gettext_noop("record without a valid key"))
            records.append(Record(key=str(key), payload=item, updated_at=_time(item.get("updated_at"))))
        more = current < page_count
        return Page(records=records, cursor=current + 1 if more else None, has_more=more)


def _set_body(s: dict, workout: bool = False) -> dict:
    found = {
        "type": s.get("type") or "normal",
        "weight_kg": s.get("weight_kg"),
        "reps": s.get("reps"),
        "distance_meters": s.get("distance_meters"),
        "duration_seconds": s.get("duration_seconds"),
        "custom_metric": None,
    }
    if workout:
        found["rpe"] = s.get("rpe")
    elif s.get("rep_range"):
        found["rep_range"] = s["rep_range"]
    return found


def _exercise_body(e: dict, workout: bool = False) -> dict:
    found = {
        "exercise_template_id": e["exercise_template_id"],
        "superset_id": None,
        "sets": [_set_body(s, workout) for s in e["sets"]],
    }
    if not workout:
        found["rest_seconds"] = e.get("rest_seconds", 90)
    notes = e.get("notes") if isinstance(e.get("notes"), list) else [e["note"]] if e.get("note") else []
    if notes:  # Hevy's pinned notes; the old single "notes" is deprecated
        found["pinned_notes"] = [{"content": str(n)[:1000]} for n in notes if str(n).strip()]
    return found


def _routine_body(routine: dict) -> dict:
    return {
        "title": routine["title"][:100],
        "folder_id": routine.get("folder_id"),
        "notes": (routine.get("notes") or "")[:1000],
        "exercises": [_exercise_body(e) for e in routine["exercises"]],
    }


def _created_id(data: dict, field: str) -> str:
    """Hevy answers {"routine": {...}} or a one-element list, {"workout": [{...}]}."""
    created = data.get(field)
    created = created[0] if isinstance(created, list) and created else created
    return str(created.get("id", "")) if isinstance(created, dict) else ""
