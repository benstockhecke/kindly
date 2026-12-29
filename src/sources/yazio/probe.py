"""
One-off structure check against a real YAZIO account (ADR-0080, before the
adapter is written).

YAZIO has no public interface; the app talks to an undocumented one
(https://yzapi.yazio.com). What is known about it comes from community
projects that disagree on the version (v15, v16, v20), on how the sign-in is
sent (form or JSON) and on the shape of the answers. This check answers that
without storing or printing any data: only HTTP status codes, field names,
the *kind* of each value (e.g. "float", "str:uuid"), counts, and a few
settings that are no health data (units, time zone offset). Never names of
foods, amounts, weights, dates of entries, the address or the password.
Nothing is written to the database.

Run by the operator in a terminal of their own (everything is typed in hidden):
    docker --context kindly-dev compose exec worker python manage.py probe_yazio
"""

from __future__ import annotations

import re
import time
from datetime import timedelta

import httpx
from django.utils import timezone

from core import net

from ..hevy.probe import kind, structure

BASE = "https://yzapi.yazio.com"
VERSIONS = ("v15", "v16", "v20")
DAYS = 14
# Settings that are shown with their value: units and time zone, no health data.
SHOWN = {"unit_mass", "unit_energy", "unit_length", "unit_serving", "unit_glucose", "timezone_offset", "locale"}
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}")


def neutral(value):
    """Dictionaries keyed by ids or dates get neutral keys, so no id or date
    is printed as a field name."""
    if isinstance(value, dict):
        return {
            ("<uuid>" if UUID.match(str(k)) else "<date>" if DATE.match(str(k)) else k): neutral(v)
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [neutral(v) for v in value]
    return value


class Probe:
    def __init__(self, credentials: dict, write, transport=None, pause: float = 0.5):
        self.c, self.write, self.pause = credentials, write, pause
        self.client = net.client(
            base_url=BASE,
            timeout=30,
            follow_redirects=False,
            transport=transport,
            headers={"User-Agent": "kindly/1 (personal health diary; structure check)"},
        )
        self.token, self.refresh, self.requests = None, None, 0

    def call(self, method, path, **kwargs):
        time.sleep(self.pause)  # polite
        self.requests += 1
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        try:
            response = self.client.request(method, path, headers=headers, **kwargs)
        except httpx.HTTPError as exc:
            return f"error:{type(exc).__name__}", None
        try:
            data = response.json()
        except ValueError:
            data = None
        return response.status_code, data

    def sign_in(self) -> str | None:
        """The version and encoding that accept the password grant."""
        body = {
            "client_id": self.c["client_id"],
            "client_secret": self.c["client_secret"],
            "username": self.c["username"],
            "password": self.c["password"],
            "grant_type": "password",
        }
        for version in VERSIONS:
            for encoding in ("form", "json"):
                status, data = self.call(
                    "POST", f"/{version}/oauth/token", **({"data": body} if encoding == "form" else {"json": body})
                )
                self.write(f"  sign-in {version} ({encoding}): HTTP {status}")
                if status == 200 and isinstance(data, dict) and data.get("access_token"):
                    self.token, self.refresh = data.get("access_token"), data.get("refresh_token")
                    self.write("  token answer: " + ", ".join(f"{k}={kind(v)}" for k, v in sorted(data.items())))
                    if isinstance(data.get("expires_in"), int):
                        self.write(f"  expires_in: {data['expires_in']} s")
                    return f"{version}/{encoding}"
        return None

    def section(self, title, path, versions=VERSIONS, shown_path=None, **params):
        """Which versions answer; the structure of the first that does."""
        self.write(f"\n{title}  GET /…{shown_path or path}")
        found = None
        for version in versions:
            status, data = self.call("GET", f"/{version}{path}", params=params or None)
            self.write(f"  {version}: HTTP {status}")
            if status == 200 and found is None:
                found = (version, data)
        if found:
            version, data = found
            self.write(f"  structure ({version}): top level {kind(data)}")
            for line in structure([neutral(data)] if not isinstance(data, list) else [neutral(d) for d in data]):
                self.write(line)
        return found

    def run(self) -> None:
        w = self.write
        w("YAZIO structure check – only status codes, field names and kinds of values.\n")
        how = self.sign_in()
        if not how:
            w("\nSign-in failed with every version and encoding. Check address, password and the app's client data.")
            return
        version, encoding = how.split("/")
        w(f"\nSign-in works: {version}, {encoding}.")
        # refresh
        body = {
            "client_id": self.c["client_id"],
            "client_secret": self.c["client_secret"],
            "refresh_token": self.refresh or "",
            "grant_type": "refresh_token",
        }
        status, data = self.call(
            "POST", f"/{version}/oauth/token", **({"data": body} if encoding == "form" else {"json": body})
        )
        w(
            f"Refresh token: HTTP {status}"
            + (" (new access token)" if isinstance(data, dict) and data.get("access_token") else "")
        )
        if isinstance(data, dict) and data.get("access_token"):
            self.token = data["access_token"]

        found = self.section("Profile", "/user")
        if found and isinstance(found[1], dict):
            shown = {k: v for k, v in found[1].items() if k in SHOWN}
            w("  settings: " + ", ".join(f"{k}={v!r}" for k, v in sorted(shown.items())))

        today = timezone.localdate()
        w(f"\nDiary of today and the {DAYS - 1} days before  GET /…/user/consumed-items?date=…")
        days, statuses, products = [], {}, []
        diary_version = None
        for version in VERSIONS:
            status, data = self.call("GET", f"/{version}/user/consumed-items", params={"date": str(today)})
            statuses[version] = status
            if status == 200 and diary_version is None:
                diary_version = version
        w("  versions: " + ", ".join(f"{v}=HTTP {s}" for v, s in statuses.items()))
        if diary_version:
            per_day = []
            for offset in range(DAYS):  # today first: test entries are usually from today
                day = today - timedelta(days=offset)
                status, data = self.call("GET", f"/{diary_version}/user/consumed-items", params={"date": str(day)})
                if status != 200:
                    per_day.append(f"HTTP {status}")
                    continue
                days.append(neutral(data))
                if isinstance(data, dict):
                    per_day.append("/".join(f"{k}:{len(v)}" for k, v in data.items() if isinstance(v, list)))
                    products += [p.get("product_id") for p in data.get("products") or [] if isinstance(p, dict)]
                elif isinstance(data, list):
                    per_day.append(f"list:{len(data)}")
                    products += [p.get("product_id") for p in data if isinstance(p, dict)]
            w("  entries per day (newest first): " + "  ".join(per_day))
            w(f"  structure ({diary_version}):")
            for line in structure(days):
                w(line)
            daytimes = set()
            for day in days:
                items = (
                    [
                        *(day.get("products") or []),
                        *(day.get("recipe_portions") or []),
                        *(day.get("simple_products") or []),
                    ]
                    if isinstance(day, dict)
                    else day
                )
                daytimes |= {
                    i.get("daytime") for i in items if isinstance(i, dict) and isinstance(i.get("daytime"), str)
                }
            w("  daytime values: " + ", ".join(sorted(daytimes)))  # breakfast/lunch/... – names of meals, no data

        product = next((p for p in products if p), None)
        if product:
            found = self.section("One product of the diary", f"/products/{product}", shown_path="/products/<id>")
            if found and isinstance(found[1], dict):
                energy = (found[1].get("nutrients") or {}).get("energy.energy")
                if isinstance(energy, (int, float)):
                    w(
                        "  energy.energy magnitude: "
                        + ("below 10 – likely per gram" if energy < 10 else "10 or more – likely per 100 g")
                    )
                w(f"  base_unit: {found[1].get('base_unit')!r}")
        yesterday = str(today - timedelta(days=1))
        self.section("Daily summary", "/user/widgets/daily-summary", date=yesterday)
        self.section("Goals", "/user/goals/unmodified", date=yesterday)
        self.section("Water", "/user/water-intake", date=yesterday)
        self.section("Exercises and activity", "/user/exercises", date=yesterday)
        self.section("Weight (latest up to yesterday)", "/user/bodyvalues/weight/last", date=yesterday)
        for value in ("body_fat", "waist", "blood_pressure", "glucose"):
            self.section(f"Body value {value} (latest)", f"/user/bodyvalues/{value}/last", date=yesterday)
        self.section("Settings", "/user/settings")
        w(f"\n{self.requests} requests in total.")
