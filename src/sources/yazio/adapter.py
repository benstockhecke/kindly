"""
YAZIO adapter (food diary), ADR-0080. YAZIO offers no interface for
programs; the app talks to an undocumented one at https://yzapi.yazio.com.
The worker signs in there with the person's email address and password like
the app does and reads the diary day by day. Findings: docs/quellen/yazio.md
(checked against the live interface with probe_yazio, 2026-12-06).

Optional and at the person's own risk, as with fddb (ADR-0038): YAZIO may
block the account, and a change of the interface stops the import until
kindly is adapted. Nothing is fetched without the person's explicit consent.

How a day is read (v15):

* ``GET /user/consumed-items?date=`` gives three lists: ``products`` (an
  amount in the product's base unit, g or ml, and a ``product_id``),
  ``simple_products`` (quick entries that carry their own nutrients) and
  ``recipe_portions`` (whose shape is not known yet);
* ``GET /products/<id>`` gives the nutrients **per gram** (or ml): an entry's
  values are nutrients x amount. Products are the same for everyone and are
  kept in memory for the run;
* ``GET /user/widgets/daily-summary?date=`` gives YAZIO's own energy per
  meal. It is the check: if our sum differs from YAZIO's, the meaning of the
  numbers has changed, and nothing is stored (never wrong numbers). Energy
  YAZIO counts that is not in the products and quick entries (recipes) is
  kept per meal as one entry "Recipes", without details.

Protecting the sign-in (ADR-0038, ADR-0006): stored only encrypted for the
worker; sent only to https://yzapi.yazio.com without following redirects;
the access token lives only in the worker's memory; nothing of a request or
answer is logged, errors carry only a status code; the account is recognised
by a hash of the address.

The app's own client id and secret (the same for every YAZIO app, published
by community projects) come from the operator's settings, not the repository.
"""

from __future__ import annotations

import hashlib
import logging
from datetime import UTC, date, datetime, timedelta
from datetime import time as clock
from zoneinfo import ZoneInfo

import httpx
from django.utils.translation import gettext_lazy as _
from django.utils.translation import gettext_noop

from core import net

from .. import keys
from ..adapters import (
    AccountInfo,
    Adapter,
    AuthError,
    Capabilities,
    DataType,
    FetchRequest,
    InvalidResponse,
    Page,
    Record,
    TransientError,
)

BASE_URL = "https://yzapi.yazio.com"
VERSION = "v15"
TZ = ZoneInfo("Europe/Berlin")  # kindly's time zone; YAZIO's days are the person's local days
TIMEOUT = httpx.Timeout(30.0)
FORMAT = 1  # of the stored payload

# YAZIO's meal names -> the names kindly stores (as fddb's English ones).
MEALS = {"breakfast": "Breakfast", "lunch": "Lunch", "dinner": "Dinner", "snack": "Snacks"}
# YAZIO's nutrient keys -> kindly's keys in the stored day (the same as fddb's).
NUTRIENTS = {
    "energy.energy": "kcal",
    "nutrient.fat": "fat",
    "nutrient.carb": "carbs",
    "nutrient.protein": "protein",
    "nutrient.sugar": "sugar",
    "nutrient.dietaryfiber": "fibre",
}
MAIN = ("kcal", "fat", "carbs", "protein")
RECIPES = "Recipes"

logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)


def account_id(username: str) -> str:
    """The account, recognised without storing its address."""
    return "u-" + hashlib.sha256(f"kindly/yazio/{username.strip().lower()}".encode()).hexdigest()[:32]


def _number(value) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _local(value) -> datetime | None:
    """YAZIO's times have no zone ("2026-12-06 12:30:00"): the person's local time."""
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.strip().replace("T", " ")[:19])
    except ValueError:
        return None


class YazioAdapter(Adapter):
    source = "yazio"
    label = _("YAZIO (food diary)")
    summary = _("Food diary: what you ate and drank, with energy and nutrients")
    version = "1"
    credential_fields = {"username": _("YAZIO email address"), "password": _("YAZIO password")}
    credential_plain = ("username",)
    risk_notice = True
    short_label = "YAZIO"
    risk_how = _(
        "YAZIO has no interface for programs. %(brand)s therefore signs in with your email address and "
        "password like the YAZIO app and reads your diary day by day."
    )
    data_types = {
        "diary": DataType(
            "diary",
            _("Food diary"),
            Capabilities(time_window=timedelta(days=7)),
            domains=("nutrition",),
            overlap=timedelta(days=2),
            description=_(
                "Every entry of your YAZIO diary (name, amount, time, meal) with energy, fat, "
                "carbohydrates, protein, sugar and fibre. Recipes only with their energy and nutrients "
                "per meal."
            ),
        ),
    }
    rate_limit = (1, 1.0)

    def configured(self) -> bool:
        return bool(keys.value("yazio_client_id"))  # kindly's app there, from the administration or the environment

    def __init__(self, transport: httpx.BaseTransport | None = None):
        super().__init__()
        self._transport = transport
        self._client: httpx.Client | None = None
        self._token: str | None = None
        self._account: str | None = None
        self._products: dict[str, dict] = {}

    # -- session --

    def _app(self) -> tuple[str, str]:
        client_id = keys.value("yazio_client_id")
        secret = keys.secret("yazio_client_secret")
        if not client_id or not secret:
            raise AuthError(gettext_noop("this %(brand)s is not set up for the source yet"))
        return client_id, secret

    def _http(self) -> httpx.Client:
        if self._client is None:
            self._client = net.client(
                base_url=BASE_URL,
                timeout=TIMEOUT,
                transport=self._transport,
                follow_redirects=False,
                headers={"Accept": "application/json"},
            )
        return self._client

    def _send(self, method: str, path: str, **kwargs) -> httpx.Response:
        self.throttle()
        try:
            response = self._http().request(method, path, **kwargs)
        except httpx.TransportError:
            raise TransientError(gettext_noop("the source could not be reached")) from None
        if response.status_code == 429:
            raise TransientError(gettext_noop("the source asked to slow down"), detail="HTTP 429")
        if response.status_code >= 500:
            raise TransientError(
                gettext_noop("the source reported a temporary problem"), detail=f"HTTP {response.status_code}"
            )
        return response

    def _sign_in(self, credentials: dict) -> None:
        username, password = credentials.get("username", ""), credentials.get("password", "")
        if not username or not password:
            raise AuthError(gettext_noop("no user name or password stored"))
        client_id, secret = self._app()
        self._token = None
        response = self._send(
            "POST",
            f"/{VERSION}/oauth/token",
            data={
                "client_id": client_id,
                "client_secret": secret,
                "username": username,
                "password": password,
                "grant_type": "password",
            },
        )
        if response.status_code in (400, 401, 403):
            raise AuthError(
                gettext_noop("user name or password was rejected by the source"), detail=f"HTTP {response.status_code}"
            )
        if response.status_code != 200:
            raise InvalidResponse(
                gettext_noop("the source answered with an unexpected status"), detail=f"HTTP {response.status_code}"
            )
        answer = self._json(response)
        token = answer.get("access_token") if isinstance(answer, dict) else None
        if not isinstance(token, str) or not token:
            raise InvalidResponse(
                gettext_noop("the source changed its interface; %(brand)s needs an update"), detail="no access token"
            )
        self._token, self._account = token, username

    @staticmethod
    def _json(response: httpx.Response):
        try:
            return response.json()
        except ValueError:
            raise InvalidResponse(
                gettext_noop("the source changed its interface; %(brand)s needs an update"), detail="no JSON"
            ) from None

    def _get(self, credentials: dict, path: str, **params):
        for attempt in (1, 2):
            if self._token is None or self._account != credentials.get("username"):
                self._sign_in(credentials)
            response = self._send(
                "GET", f"/{VERSION}{path}", params=params, headers={"Authorization": f"Bearer {self._token}"}
            )
            if response.status_code == 401 and attempt == 1:
                self._token = None  # token ended: sign in again, once
                continue
            if response.status_code in (401, 403):
                raise AuthError(
                    gettext_noop("the source refused access; the account may be blocked"),
                    detail=f"HTTP {response.status_code}",
                )
            if response.status_code != 200:
                raise InvalidResponse(
                    gettext_noop("the source answered with an unexpected status"), detail=f"HTTP {response.status_code}"
                )
            return self._json(response)
        raise AuthError(gettext_noop("signing in to the source did not work"))

    # -- reading a day --

    def _product(self, credentials: dict, product_id: str) -> dict:
        if product_id not in self._products:
            found = self._get(credentials, f"/products/{product_id}")
            if not isinstance(found, dict) or not isinstance(found.get("nutrients"), dict):
                raise InvalidResponse(
                    gettext_noop("the source changed its interface; %(brand)s needs an update"),
                    detail="product without nutrients",
                )
            self._products[product_id] = {
                "name": str(found.get("name") or "")[:200],
                "unit": str(found.get("base_unit") or "g")[:8],
                "nutrients": found["nutrients"],
            }
        return self._products[product_id]

    @staticmethod
    def _values(nutrients: dict, factor: float = 1.0) -> dict:
        values = {}
        for key, ours in NUTRIENTS.items():
            value = _number(nutrients.get(key))
            if value is not None:
                values[ours] = round(value * factor, 2)
        return values

    def day(self, credentials: dict, day: date) -> dict:
        """The day as kindly stores it: {"entries": [...], "totals": {...}}."""
        items = self._get(credentials, "/user/consumed-items", date=day.isoformat())
        if not isinstance(items, dict) or not all(
            isinstance(items.get(k, []), list) for k in ("products", "simple_products", "recipe_portions")
        ):
            raise InvalidResponse(
                gettext_noop("the source changed its interface; %(brand)s needs an update"), detail="unexpected diary"
            )
        entries = []
        for item in items.get("products") or []:
            amount = _number(item.get("amount")) if isinstance(item, dict) else None
            if amount is None or not isinstance(item.get("product_id"), str):
                raise InvalidResponse(
                    gettext_noop("the source changed its interface; %(brand)s needs an update"),
                    detail="unexpected entry",
                )
            product = self._product(credentials, item["product_id"])
            entries.append(
                self._entry(
                    item, product["name"], f"{amount:g} {product['unit']}", self._values(product["nutrients"], amount)
                )
            )
        for item in items.get("simple_products") or []:
            if not isinstance(item, dict) or not isinstance(item.get("nutrients"), dict):
                raise InvalidResponse(
                    gettext_noop("the source changed its interface; %(brand)s needs an update"),
                    detail="unexpected quick entry",
                )
            entries.append(self._entry(item, str(item.get("name") or "")[:200], "", self._values(item["nutrients"])))
        recipes = len(items.get("recipe_portions") or [])
        if not entries and not recipes:
            return {"entries": [], "totals": {}}
        summary = self._get(credentials, "/user/widgets/daily-summary", date=day.isoformat())
        entries += self._check(entries, summary, recipes)
        totals = {
            k: round(sum(e.get(k) or 0.0 for e in entries), 2)
            for k in NUTRIENTS.values()
            if any(k in e for e in entries)
        }
        return {"entries": entries, "totals": totals}

    @staticmethod
    def _entry(item: dict, name: str, amount: str, values: dict) -> dict:
        when = _local(item.get("date"))
        return {
            "name": name,
            "amount": amount,
            "meal": MEALS.get(item.get("daytime"), "Snacks"),
            "time": when.strftime("%H:%M") if when else "",
            **{k: values.get(k, 0.0) for k in MAIN},
            **{k: v for k, v in values.items() if k not in MAIN},
        }

    @staticmethod
    def _check(entries: list, summary, recipes: int) -> list:
        """Compares our energy per meal with YAZIO's. Returns one entry
        "Recipes" per meal for what YAZIO counts beyond our entries (recipes,
        whose details are not read); raises if the numbers do not fit."""
        meals = summary.get("meals") if isinstance(summary, dict) else None
        if not isinstance(meals, dict):
            raise InvalidResponse(
                gettext_noop("the source changed its interface; %(brand)s needs an update"),
                detail="unexpected daily summary",
            )
        rest = []
        for key, name in MEALS.items():
            nutrients = ((meals.get(key) or {}).get("nutrients") or {}) if isinstance(meals.get(key), dict) else {}
            theirs = {ours: _number(nutrients.get(k)) or 0.0 for k, ours in NUTRIENTS.items() if ours in MAIN}
            ours = {k: sum(e[k] for e in entries if e["meal"] == name) for k in MAIN}
            missing = theirs["kcal"] - ours["kcal"]
            tolerance = max(3.0, 0.02 * theirs["kcal"])
            if missing < -tolerance or (missing > tolerance and not recipes):
                raise InvalidResponse(
                    gettext_noop("the source changed its interface; %(brand)s needs an update"),
                    detail="entries do not add up to the meal",
                )
            if missing > tolerance:
                rest.append(
                    {
                        "name": RECIPES,
                        "amount": "",
                        "meal": name,
                        "time": "",
                        **{k: round(max(theirs[k] - ours[k], 0.0), 2) for k in MAIN},
                    }
                )
        return rest

    # -- adapter --

    def verify(self, credentials: dict) -> AccountInfo:
        self._token = None
        self._get(credentials, "/user/consumed-items", date=datetime.now(TZ).date().isoformat())
        return AccountInfo(external_id=account_id(credentials["username"]))

    def fetch(self, credentials: dict, request: FetchRequest) -> Page:
        if request.data_type != "diary" or request.start is None or request.end is None:
            raise InvalidResponse(gettext_noop("unknown data type"))
        first = request.start.astimezone(TZ).date()
        last = (request.end - timedelta(microseconds=1)).astimezone(TZ).date()
        records = []
        day = first
        while day <= last:
            found = self.day(credentials, day)
            key = day.isoformat()
            if found["entries"]:
                moment = datetime.combine(day, clock(0), tzinfo=TZ).astimezone(UTC)
                records.append(
                    Record(
                        key=key,
                        payload={"format": FORMAT, "day": key, **found},
                        occurred_at=moment,
                        occurred_tz="Europe/Berlin",
                    )
                )
            else:  # nothing (any more) on this day
                records.append(Record(key=key, deleted=True))
            day += timedelta(days=1)
        return Page(records=records, account_id=account_id(credentials["username"]))
