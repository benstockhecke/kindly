"""
One-off structure check of Hevy's answers.

Answers the open questions from docs/quellen/hevy.md without storing or
printing any data: the output contains only field names, value *kinds*
(e.g. "str:uuid", "float"), page counts, HTTP status codes and yes/no
answers. Never titles, ids, weights, dates or the key. Nothing is written to
the database.

Run by the operator in a terminal of their own (the key is typed in hidden):
    docker --context kindly-dev compose exec worker python manage.py probe_hevy
"""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import timedelta

from django.utils.dateparse import parse_datetime

from .adapter import LISTS, HevyAdapter, _iso

MAX_FEED_PAGES = 30

PATTERNS = [
    ("uuid", re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)),
    ("datetime-utc-z", re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")),
    ("datetime-utc-z-fraction", re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d+Z$")),
    ("datetime-offset", re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?[+-]\d{2}:?\d{2}$")),
    ("datetime-no-zone", re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(\.\d+)?$")),
    ("date", re.compile(r"^\d{4}-\d{2}-\d{2}$")),
    ("url", re.compile(r"^https?://")),
    ("hex", re.compile(r"^[0-9A-Fa-f]{6,16}$")),
]


def kind(value) -> str:
    """The kind of a value, never the value itself."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int):
        return "int"
    if isinstance(value, float):
        return "float"
    if isinstance(value, str):
        if value == "":
            return "str:empty"
        for name, pattern in PATTERNS:
            if pattern.match(value):
                return f"str:{name}"
        return "str"
    if isinstance(value, dict):
        return "object"
    if isinstance(value, list):
        return "list"
    return type(value).__name__


def walk(value, path: str, kinds: dict, counts: dict) -> None:
    kinds[path].add(kind(value))
    counts[path] += 1
    if isinstance(value, dict):
        for key, child in value.items():
            walk(child, f"{path}.{key}" if path else str(key), kinds, counts)
    elif isinstance(value, list):
        for child in value:
            walk(child, f"{path}[]", kinds, counts)


def structure(items: list) -> list[str]:
    """Field paths with their kinds and how many items have them."""
    kinds, counts = defaultdict(set), defaultdict(int)
    for item in items:
        walk(item, "", kinds, counts)
    lines = []
    for path in sorted(p for p in kinds if p):
        lines.append(f"    {path}: {'|'.join(sorted(kinds[path]))}  (x{counts[path]})")
    return lines


class Probe:
    def __init__(self, adapter: HevyAdapter, credentials: dict, write):
        self.adapter, self.key, self.write = adapter, credentials["api_key"], write
        self.requests = 0

    def get(self, path: str, **params):
        self.adapter.throttle()
        self.requests += 1
        response = self.adapter._client.get(path, params=params or None, headers={"api-key": self.key})
        try:
            data = response.json()
        except ValueError:
            data = None
        return response.status_code, data, response.headers

    def feed(self, since: str, max_pages: int = MAX_FEED_PAGES) -> tuple[list, int | None]:
        events, page, page_count = [], 1, None
        while page <= max_pages:
            status, data, _ = self.get("/v1/workouts/events", since=since, page=page, pageSize=10)
            if status != 200 or not isinstance(data, dict):
                return events, status
            page_count = data.get("page_count")
            events += data.get("events") or []
            if not isinstance(page_count, int) or page >= page_count:
                break
            page += 1
        return events, page_count

    @staticmethod
    def updated_ids(events) -> set:
        return {
            e["workout"].get("id")
            for e in events
            if isinstance(e, dict) and e.get("type") == "updated" and isinstance(e.get("workout"), dict)
        }

    def run(self) -> None:
        w = self.write
        w("kindly – Strukturtest Hevy. Ausgabe enthält nur Feldnamen, Typen, Zähler und Ja/Nein.")

        status, data, headers = self.get("/v1/user/info")
        w(f"\n[Konto] /v1/user/info: HTTP {status}")
        if status != 200:
            w("  Abbruch: Schlüssel abgelehnt oder Konto nicht erreichbar.")
            return
        w("\n".join(structure([data])))
        rate = sorted(h for h in headers if "rate" in h.lower() or "limit" in h.lower())
        w(f"  Rate-Limit-Header: {', '.join(rate) if rate else 'keine'}")

        # Workouts list
        status, data, _ = self.get("/v1/workouts", page=1, pageSize=10)
        workouts = (data or {}).get("workouts") or []
        w(
            f"\n[Workouts] /v1/workouts: HTTP {status}, page_count={(data or {}).get('page_count')}, Einträge Seite 1={len(workouts)}"
        )
        w("\n".join(structure(workouts)))
        starts = [parse_datetime(x.get("start_time") or "") for x in workouts if isinstance(x, dict)]
        starts = [s for s in starts if s]
        if len(starts) > 1:
            order = (
                "absteigend (neueste zuerst)"
                if starts == sorted(starts, reverse=True)
                else ("aufsteigend" if starts == sorted(starts) else "gemischt")
            )
            w(f"  Reihenfolge nach start_time: {order}")

        # Feed
        events, page_count = self.feed("1970-01-01T00:00:00Z", max_pages=3)
        types = defaultdict(int)
        for e in events:
            types[e.get("type") if isinstance(e, dict) else "?"] += 1
        w(
            f"\n[Feed] /v1/workouts/events since=1970: page_count={page_count}, Ereignisse in den ersten 3 Seiten: {dict(types)}"
        )
        w("\n".join(structure(events)))

        self.feed_questions(workouts)

        # Other lists
        for data_type, (path, field, size) in LISTS.items():
            status, data, _ = self.get(path, page=1, pageSize=size)
            items = (data or {}).get(field) or []
            count = (data or {}).get("page_count")
            w(f"\n[{data_type}] {path}: HTTP {status}, page_count={count}, Einträge Seite 1={len(items)}")
            w("\n".join(structure(items[:20])))
            beyond = (count if isinstance(count, int) else 1) + 1
            status, data, _ = self.get(path, page=beyond, pageSize=size)
            w(
                f"  Seite hinter der letzten (page_count+1): HTTP {status}, Einträge={len((data or {}).get(field) or [])}"
            )

        status, data, _ = self.get("/v1/workouts", page=10_000, pageSize=10)
        w(f"\n[Workouts] Seite weit hinter der letzten: HTTP {status}")
        w(f"\nAnfragen insgesamt: {self.requests}")

    def feed_questions(self, workouts: list) -> None:
        w = self.write
        w("\n[Feed-Fragen]")
        dated = [
            x
            for x in workouts
            if isinstance(x, dict)
            and parse_datetime(x.get("created_at") or "")
            and parse_datetime(x.get("updated_at") or "")
        ]
        if not dated:
            w("  Nicht bestimmbar: keine Workouts mit created_at/updated_at auf Seite 1.")
            return

        # 1. Do newly created workouts appear as "updated" events?
        sample = dated[:3]
        found = 0
        for x in sample:
            since = _iso(parse_datetime(x["created_at"]) - timedelta(seconds=1))
            if x.get("id") in self.updated_ids(self.feed(since)[0]):
                found += 1
        w(f"  1. Neue Workouts erscheinen im Feed als 'updated': {found} von {len(sample)} geprüften")

        # 2. Is "since" inclusive?
        x = dated[0]
        updated = parse_datetime(x["updated_at"])
        exact = x.get("id") in self.updated_ids(self.feed(_iso(updated))[0])
        later = x.get("id") in self.updated_ids(self.feed(_iso(updated + timedelta(seconds=1)))[0])
        w(
            f"  2. since = updated_at liefert das Workout: {'ja' if exact else 'nein'}; since = updated_at + 1 s: {'ja' if later else 'nein'}"
        )

        # 3. Does "since" filter by updated_at or by created_at?
        edited = [
            y for y in dated if parse_datetime(y["updated_at"]) - parse_datetime(y["created_at"]) > timedelta(hours=1)
        ]
        if not edited:
            w(
                "  3. Filterfeld: nicht bestimmbar (kein Workout auf Seite 1, das mehr als 1 h nach dem Anlegen bearbeitet wurde)"
            )
        else:
            y = edited[0]
            created, upd = parse_datetime(y["created_at"]), parse_datetime(y["updated_at"])
            middle = _iso(created + (upd - created) / 2)
            hit = y.get("id") in self.updated_ids(self.feed(middle)[0])
            w(
                f"  3. Filterfeld: {'updated_at' if hit else 'created_at (oder anderes)'} "
                f"(since zwischen Anlegen und Bearbeiten {'liefert' if hit else 'liefert nicht'} das Workout)"
            )
