"""
One-off structure check against a real Garmin account (Connect Personal API).

Answers the open questions from docs/quellen/garmin.md without storing or
printing any data: the output contains only field names, value *kinds*,
counts, HTTP status codes and yes/no answers. Never values, ids, dates of
records, names or the key. Path segments that look like data (numbers,
dates) are replaced by placeholders. Nothing is written to the database.

    docker --context kindly-dev compose exec worker python manage.py probe_garmin
"""

from __future__ import annotations

import base64
import json
import re
import time
import zoneinfo
from collections import defaultdict
from datetime import date, datetime, timedelta

import httpx

from core import net
from sources.hevy.probe import kind

BASE_URL = "https://personal.connectapi.garmin.com"
TOKEN_PATH = "/personalapitoken-service/personal-api/personal-api-key/token"
PAUSE = 1.0  # seconds between requests; Garmin publishes no limit

# Range endpoints: name -> (path template or path, style). style "path": dates
# in the path; "query": startDate/endDate parameters.
RANGES = {
    "dailysummaries": ("/usersummary-service/v2/dailysummaries", "query"),
    "sleep_summaries": ("/sleep-service/sleep/dailySleepSummariesByDate", "query"),
    "body_battery": ("/wellness-service/wellness/bodyBattery/reports/daily", "query"),
    "hrv_daily": ("/hrv-service/hrv/daily/{start}/{end}", "path"),
    "weight": ("/weight-service/weight/range/{start}/{end}", "path"),
    "steps": ("/usersummary-service/stats/steps/daily/{start}/{end}", "path"),
    "stress": ("/usersummary-service/stats/stress/daily/{start}/{end}", "path"),
    "hydration": ("/usersummary-service/stats/hydration/daily/{start}/{end}", "path"),
    "vo2max": ("/metrics-service/metrics/maxmet/daily/{start}/{end}", "path"),
    "wellness_activities": ("/wellnessactivity-service/activity/summary/range/{start}/{end}", "path"),
    "weight_goals": ("/goal-service/goal/user/effective/weightgoal/{start}/{end}", "path"),
}
WINDOW_TESTS = (7, 28, 29, 31, 32, 90, 364, 365, 366)

# Per-day endpoints: name -> (path, style). style "query": ?date=; "path": /{date}
DAYS = {
    "sleep": ("/sleep-service/sleep/dailySleep", "query"),
    "hrv": ("/hrv-service/hrv/{day}", "path"),
    "heart_rate": ("/wellness-service/wellness/dailyHeartRate", "query"),
    "spo2": ("/wellness-service/wellness/daily/spo2acclimation/{day}", "path"),
    "fitness_age": ("/fitnessage-service/fitnessage/v2/{day}", "path"),
    "food_logs": ("/nutrition-service/food/logs/{day}", "path"),
    "menstrual_summary": ("/periodichealth-service/menstrualcycle/summary/{day}", "path"),
}
HISTORY_TESTS = (1, 30, 90, 150, 180, 270, 365, 730, 1500, 3000)
HISTORY_TYPES = ("dailysummaries", "sleep", "hrv", "heart_rate", "body_battery", "spo2")

DATA_SEGMENT = re.compile(r"^(\d+|\d{4}-\d{2}-\d{2}.*)$")


def _segment(key) -> str:
    key = str(key)
    return "<key>" if DATA_SEGMENT.match(key) else key


def walk(value, path: str, kinds: dict, counts: dict) -> None:
    kinds[path].add(kind(value))
    counts[path] += 1
    if isinstance(value, dict):
        for key, child in value.items():
            walk(child, f"{path}.{_segment(key)}" if path else _segment(key), kinds, counts)
    elif isinstance(value, list):
        for child in value:
            walk(child, f"{path}[]", kinds, counts)


def structure(value, indent: str = "    ") -> list[str]:
    kinds, counts = defaultdict(set), defaultdict(int)
    walk(value, "", kinds, counts)
    return [f"{indent}{p or '<root>'}: {'|'.join(sorted(kinds[p]))}  (x{counts[p]})" for p in sorted(kinds)]


def leaves(value) -> int:
    """Number of non-null, non-empty leaf values: 'is there data?' as a count."""
    if isinstance(value, dict):
        return sum(leaves(v) for v in value.values())
    if isinstance(value, list):
        return sum(leaves(v) for v in value)
    return 0 if value in (None, "", []) else 1


def jwt_claims(token: str) -> dict | None:
    try:
        part = token.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
    except (IndexError, ValueError):
        return None


def find_values(value, names: set, found: dict) -> None:
    """Collect values of the given field names anywhere in a response (kept in memory only)."""
    if isinstance(value, dict):
        for key, child in value.items():
            if key in names and isinstance(child, (str, int)) and not isinstance(child, bool):
                found[key].add(str(child))
            find_values(child, names, found)
    elif isinstance(value, list):
        for child in value:
            find_values(child, names, found)


ID_FIELDS = {"userProfilePk", "userProfileId", "userProfilePK", "ownerId", "userId", "profileId"}


class Probe:
    def __init__(self, key: str, write, today: date | None = None, transport=None, sleep=time.sleep):
        self.key, self.write, self._sleep = key, write, sleep
        self.client = net.client(
            base_url=BASE_URL, timeout=30.0, headers={"User-Agent": "kindly/1"}, transport=transport
        )
        self.token = ""
        self.requests = 0
        self.ids: dict[str, set] = defaultdict(set)  # in memory only, compared, never printed
        self.today = today or datetime.now(zoneinfo.ZoneInfo("Europe/Berlin")).date()

    def _pause(self):
        if self.requests:
            self._sleep(PAUSE)
        self.requests += 1

    def get(self, path: str, params: dict | None = None):
        self._pause()
        try:
            response = self.client.get(
                path, params=params, headers={"Accept": "application/json", "Authorization": f"Bearer {self.token}"}
            )
        except httpx.TransportError as exc:
            return f"transport:{type(exc).__name__}", None, {}
        data = None
        if response.content:
            try:
                data = response.json()
            except ValueError:
                data = "<not json>"
        if data is not None and data != "<not json>":
            find_values(data, ID_FIELDS, self.ids)
        return response.status_code, data, response.headers

    def range_get(self, name: str, start: date, end: date):
        path, style = RANGES[name]
        if style == "path":
            return self.get(path.format(start=start.isoformat(), end=end.isoformat()))
        return self.get(path, {"startDate": start.isoformat(), "endDate": end.isoformat()})

    def day_get(self, name: str, day: date):
        path, style = DAYS[name]
        if style == "path":
            return self.get(path.format(day=day.isoformat()))
        return self.get(path, {"date": day.isoformat()})

    def run(self) -> None:
        w = self.write
        w("kindly – Strukturtest Garmin. Ausgabe enthält nur Feldnamen, Typen, Zähler, Statuscodes und Ja/Nein.")
        if not self.token_section():
            return
        self.profile_section()
        self.range_sections()
        self.day_sections()
        self.history_section()
        self.activity_section()
        self.edge_section()
        self.account_section()
        w(f"\nAnfragen insgesamt: {self.requests}")

    # -- sections --

    def token_section(self) -> bool:
        w = self.write
        self._pause()
        response = self.client.post(TOKEN_PATH, headers={"Accept": "*/*", "Authorization": f"ApiKey {self.key}"})
        w(
            f"\n[Token] POST {TOKEN_PATH}: HTTP {response.status_code}, Content-Type: {response.headers.get('content-type', '-')}"
        )
        if response.status_code != 200:
            w("  Abbruch: Schlüssel abgelehnt.")
            return False
        self.token = response.text.strip()
        claims = jwt_claims(self.token)
        w(f"  Antwort ist ein JWT: {'ja' if claims is not None else 'nein'}")
        if claims:
            w("  Claims:")
            w("\n".join(structure(claims, "    ")))
            if isinstance(claims.get("exp"), (int, float)) and isinstance(claims.get("iat"), (int, float)):
                w(f"  Gültigkeit (exp - iat): {(claims['exp'] - claims['iat']) / 3600:.1f} h")
            self.claims = claims
        rate = sorted(
            h for h in response.headers if "rate" in h.lower() or "limit" in h.lower() or "retry" in h.lower()
        )
        w(f"  Rate-Limit-Header: {', '.join(rate) if rate else 'keine'}")
        return True

    def profile_section(self) -> None:
        w = self.write
        status, data, headers = self.get("/userprofile-service/userprofile/settings")
        w(f"\n[Profil] settings: HTTP {status}")
        if isinstance(data, (dict, list)):
            w("\n".join(structure(data)))
            tz = None
            if isinstance(data, dict):
                tz = data.get("timeZone") or (data.get("userData") or {}).get("timeZone")
            if isinstance(tz, str):
                try:
                    zoneinfo.ZoneInfo(tz)
                    valid = "ja"
                except (zoneinfo.ZoneInfoNotFoundError, ValueError):
                    valid = "nein"
                w(f"  timeZone ist eine gültige IANA-Zone: {valid}")
        rate = sorted(h for h in headers if "rate" in h.lower() or "limit" in h.lower() or "retry" in h.lower())
        w(f"  Rate-Limit-Header (GET): {', '.join(rate) if rate else 'keine'}")

    def range_sections(self) -> None:
        w = self.write
        end = self.today - timedelta(days=1)
        for name in RANGES:
            status, data, _ = self.range_get(name, end - timedelta(days=6), end)
            top = kind(data)
            count = (
                len(data)
                if isinstance(data, list)
                else (len(data.get("data")) if isinstance(data, dict) and isinstance(data.get("data"), list) else "-")
            )
            w(f"\n[{name}] letzte 7 Tage: HTTP {status}, oben: {top}, Einträge: {count}")
            if isinstance(data, (dict, list)):
                w("\n".join(structure(data)))
            results = []
            for days in WINDOW_TESTS[1:]:
                status, data, _ = self.range_get(name, end - timedelta(days=days - 1), end)
                results.append(f"{days}d={status}")
            w(f"  Fensterlängen: {', '.join(results)}")

    def day_sections(self) -> None:
        w = self.write
        day = self.today - timedelta(days=1)
        for name in DAYS:
            status, data, _ = self.day_get(name, day)
            w(f"\n[{name}] gestern: HTTP {status}, oben: {kind(data)}, Werte: {leaves(data)}")
            if isinstance(data, (dict, list)):
                w("\n".join(structure(data)))

    def history_section(self) -> None:
        w = self.write
        w("\n[Historie] Werte (Anzahl nicht leerer Felder) je Tag vor N Tagen")
        for name in HISTORY_TYPES:
            results = []
            for days in HISTORY_TESTS:
                day = self.today - timedelta(days=days)
                if name in RANGES:
                    status, data, _ = self.range_get(name, day, day)
                else:
                    status, data, _ = self.day_get(name, day)
                results.append(f"{days}d:{status}/{leaves(data) if status == 200 else '-'}")
            w(f"  {name}: {', '.join(results)}")

    def activity_section(self) -> None:
        w = self.write
        path = "/activitylist-service/activities/search/activities"
        status, data, _ = self.get(path, {"start": 0, "limit": 10})
        items = data if isinstance(data, list) else []
        w(f"\n[Aktivitäten] Suche ohne Datum, limit=10: HTTP {status}, oben: {kind(data)}, Einträge: {len(items)}")
        if isinstance(data, (dict, list)):
            w("\n".join(structure(items or data)))
        starts = [
            x.get("startTimeGMT") for x in items if isinstance(x, dict) and isinstance(x.get("startTimeGMT"), str)
        ]
        if len(starts) > 1:
            order = (
                "absteigend (neueste zuerst)"
                if starts == sorted(starts, reverse=True)
                else ("aufsteigend" if starts == sorted(starts) else "gemischt")
            )
            w(f"  Reihenfolge nach startTimeGMT: {order}")
        for limit in (100, 101, 1000):
            status, data, _ = self.get(path, {"start": 0, "limit": limit})
            w(f"  limit={limit}: HTTP {status}, Einträge: {len(data) if isinstance(data, list) else '-'}")
        end = self.today
        start = end - timedelta(days=365)
        status, data, _ = self.get(
            path, {"start": 0, "limit": 100, "startDate": start.isoformat(), "endDate": end.isoformat()}
        )
        n = len(data) if isinstance(data, list) else "-"
        w(f"  mit startDate/endDate (365 Tage): HTTP {status}, Einträge: {n}")
        if isinstance(data, list) and data:
            status2, data2, _ = self.get(
                path, {"start": len(data), "limit": 100, "startDate": start.isoformat(), "endDate": end.isoformat()}
            )
            w(
                f"  nächste Seite (start=Anzahl): HTTP {status2}, Einträge: {len(data2) if isinstance(data2, list) else '-'}"
            )
            last = data[-1].get("startTimeLocal") if isinstance(data[-1], dict) else None
            if isinstance(last, str):
                day = last[:10]
                status3, data3, _ = self.get(path, {"start": 0, "limit": 100, "startDate": day, "endDate": day})
                inside = isinstance(data3, list) and any(
                    isinstance(x, dict) and x.get("activityId") == data[-1].get("activityId") for x in data3
                )
                w(
                    f"  endDate inklusiv (Aktivität am letzten Tag gefunden): {'ja' if inside else 'nein'} (HTTP {status3})"
                )
        if items and isinstance(items[0], dict) and items[0].get("activityId") is not None:
            aid = items[0]["activityId"]
            status, detail, _ = self.get(f"/activity-service/activity/{aid}")
            w(f"\n[Aktivität Detail]: HTTP {status}")
            if isinstance(detail, (dict, list)):
                w("\n".join(structure(detail)))
                summary_keys = set(items[0]) if isinstance(items[0], dict) else set()
                detail_keys = set(detail) if isinstance(detail, dict) else set()
                w(
                    f"  Felder nur im Detail: {len(detail_keys - summary_keys)}, nur in der Liste: {len(summary_keys - detail_keys)}"
                )
            status, workouts, _ = self.get(f"/activity-service/activity/{aid}/workouts")
            w(f"\n[Aktivität Workouts]: HTTP {status}, oben: {kind(workouts)}")
            if isinstance(workouts, (dict, list)):
                w("\n".join(structure(workouts)))
            tz = (detail or {}).get("timeZoneUnitDTO") if isinstance(detail, dict) else None
            tz = tz or (items[0].get("timeZoneUnitDTO") if isinstance(items[0], dict) else None)
            if isinstance(tz, dict):
                for field in ("unitKey", "timeZone"):
                    value = tz.get(field)
                    if isinstance(value, str):
                        try:
                            zoneinfo.ZoneInfo(value)
                            ok = "ja"
                        except (zoneinfo.ZoneInfoNotFoundError, ValueError):
                            ok = "nein"
                        w(f"  timeZoneUnitDTO.{field} ist gültige IANA-Zone: {ok}")
        status, types, _ = self.get("/activity-service/activity/activityTypes/simple")
        w(
            f"\n[Aktivitätstypen]: HTTP {status}, oben: {kind(types)}, Einträge: {len(types) if isinstance(types, list) else '-'}"
        )

    def edge_section(self) -> None:
        w = self.write
        future = self.today + timedelta(days=10)
        status, data, _ = self.range_get("dailysummaries", future, future)
        w(f"\n[Randfälle] dailysummaries in der Zukunft: HTTP {status}, oben: {kind(data)}, Werte: {leaves(data)}")
        status, data, _ = self.day_get("sleep", future)
        w(f"  sleep in der Zukunft: HTTP {status}, oben: {kind(data)}, Werte: {leaves(data)}")
        status, data, _ = self.range_get("dailysummaries", self.today, self.today - timedelta(days=3))
        w(f"  dailysummaries mit Ende vor Start: HTTP {status}")
        saved, self.token = self.token, self.token[:-4] + "AAAA"
        status, _, _ = self.get("/userprofile-service/userprofile/settings")
        self.token = saved
        w(f"  ungültiges Bearer-Token: HTTP {status}")

    def account_section(self) -> None:
        w = self.write
        w("\n[Konto-ID]")
        for name, values in sorted(self.ids.items()):
            w(f"  {name}: in Antworten gefunden, verschiedene Werte: {len(values)}")
        pk = self.ids.get("userProfilePk") or self.ids.get("userProfileId") or set()
        claims = getattr(self, "claims", {}) or {}
        matches = [c for c, v in claims.items() if isinstance(v, (str, int)) and str(v) in pk]
        w(
            f"  JWT-Claims mit demselben Wert wie userProfilePk/userProfileId: {', '.join(matches) if matches else 'keine'}"
        )
        same = {n: bool(v & pk) for n, v in self.ids.items() if n not in ("userProfilePk",)}
        w(
            f"  Stimmen mit userProfilePk überein: {', '.join(f'{n}={"ja" if s else "nein"}' for n, s in sorted(same.items())) or '-'}"
        )
