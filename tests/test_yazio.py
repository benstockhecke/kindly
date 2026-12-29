"""
YAZIO (ADR-0080): the structure check prints field names and kinds, never
data. Synthetic answers through a fake transport, no network.
"""

import json

import httpx

from sources.yazio.probe import Probe

SECRET = "synthetic-password-42"


def _fake(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    if path.endswith("/oauth/token"):
        if path.startswith("/v15") and request.headers.get("content-type", "").startswith("application/json"):
            return httpx.Response(
                200, json={"access_token": "t", "refresh_token": "r", "expires_in": 172800, "token_type": "bearer"}
            )
        return httpx.Response(400, json={"error": "invalid_request"})
    if not path.startswith("/v15"):
        return httpx.Response(404)
    if path.endswith("/user"):
        return httpx.Response(
            200,
            json={
                "email": "kim@example.com",
                "unit_mass": "kg",
                "unit_energy": "kcal",
                "start_weight": 81.5,
                "timezone_offset": 60,
            },
        )
    if path.endswith("/consumed-items"):
        return httpx.Response(
            200,
            json={
                "products": [
                    {
                        "id": "0b8f0f6e-1111-2222-3333-444455556666",
                        "date": "2026-12-05 08:12:00",
                        "daytime": "breakfast",
                        "product_id": "1b8f0f6e-1111-2222-3333-444455556666",
                        "amount": 150.0,
                        "serving": "g",
                        "serving_quantity": 100.0,
                    }
                ],
                "recipe_portions": [],
                "simple_products": [
                    {"name": "Synthetischer Apfelkuchen", "daytime": "snack", "nutrients": {"energy.energy": 312.0}}
                ],
            },
        )
    if "/products/" in path:
        return httpx.Response(
            200,
            json={
                "name": "Synthetisches Müsli",
                "base_unit": "g",
                "nutrients": {"energy.energy": 3.71, "nutrient.fat": 0.07},
            },
        )
    return httpx.Response(404)


def test_the_structure_check_shows_no_data():
    lines = []
    Probe(
        {"username": "kim@example.com", "password": SECRET, "client_id": "c", "client_secret": "s"},
        lines.append,
        transport=httpx.MockTransport(_fake),
        pause=0,
    ).run()
    out = "\n".join(lines)
    assert "Sign-in works: v15, json." in out
    assert "products[].amount: float" in out and "simple_products[].nutrients.energy.energy: float" in out
    assert "likely per gram" in out and "unit_energy='kcal'" in out and "daytime values: breakfast, snack" in out
    for secret in (
        SECRET,
        "kim@example.com",
        "Apfelkuchen",
        "Müsli",
        "81.5",
        "150",
        "312",
        "3.71",
        "2026-12-05",
        "0b8f0f6e",
        "1b8f0f6e",
    ):
        assert secret not in out, secret
    json.dumps(lines)  # plain text only


# --- The adapter against a fake YAZIO (shapes as seen with probe_yazio, 2026-12-06) -------------------

import logging  # noqa: E402
from datetime import UTC, date, datetime, timedelta  # noqa: E402
from urllib.parse import parse_qs  # noqa: E402

import pytest  # noqa: E402
from django.urls import reverse  # noqa: E402

from core.rls import subject_context  # noqa: E402
from sources import crypto, registry  # noqa: E402
from sources.adapters import AuthError, FetchRequest, InvalidResponse, Strategy  # noqa: E402
from sources.models import SourceConnection, SourceCredential  # noqa: E402
from sources.yazio.adapter import TZ, YazioAdapter  # noqa: E402
from test_health import observations, translate  # noqa: E402
from test_sync import records, runs, work  # noqa: E402

EMAIL, PASSWORD = "synthetic-eater@example.com", "Synthetic-Pass-0000!"
CREDS = {"username": EMAIL, "password": PASSWORD}
OATS, MILK = "a0000000-0000-4000-8000-000000000001", "a0000000-0000-4000-8000-000000000002"
PRODUCTS = {  # per gram (or ml), as YAZIO gives them
    OATS: {
        "name": "Synthetic Oats",
        "base_unit": "g",
        "nutrients": {
            "energy.energy": 3.7,
            "nutrient.fat": 0.07,
            "nutrient.carb": 0.59,
            "nutrient.protein": 0.135,
            "nutrient.sugar": 0.01,
            "nutrient.dietaryfiber": 0.1,
            "vitamin.c": 0.0,
        },
    },
    MILK: {
        "name": "Synthetic Milk",
        "base_unit": "ml",
        "nutrients": {"energy.energy": 0.64, "nutrient.fat": 0.035, "nutrient.carb": 0.048, "nutrient.protein": 0.034},
    },
}


def _item(product, amount, daytime, at):
    return {
        "id": f"e-{product[-1]}-{at}",
        "date": at,
        "daytime": daytime,
        "product_id": product,
        "amount": amount,
        "serving": "portion",
        "serving_quantity": 1,
        "type": "product",
    }


DAYS = {
    date(2026, 11, 29): {
        "products": [
            _item(OATS, 60, "breakfast", "2026-11-29 07:45:00"),
            _item(MILK, 200, "breakfast", "2026-11-29 07:46:00"),
        ],
        "simple_products": [
            {
                "id": "s-1",
                "date": "2026-11-29 19:10:00",
                "daytime": "dinner",
                "name": "Synthetic Stew",
                "is_ai_generated": False,
                "type": "simple",
                "nutrients": {"energy.energy": 650, "nutrient.carb": 60, "nutrient.fat": 25, "nutrient.protein": 40},
            }
        ],
        "recipe_portions": [],
    },
    date(2026, 11, 30): {"products": [], "simple_products": [], "recipe_portions": [{"recipe_id": "r"}]},
}
RECIPE_KCAL = 480  # what YAZIO counts for the recipe on 2026-11-30 (lunch)


class FakeYazio:
    def __init__(self):
        self.days = dict(DAYS)
        self.requests: list[httpx.Request] = []
        self.tokens = 0
        self.expire_next = False
        self.summary_shift = 0.0

    def summary(self, day):
        items = self.days.get(day, {})
        meals = {
            m: {
                "energy_goal": 500.0,
                "nutrients": {"energy.energy": 0, "nutrient.carb": 0, "nutrient.fat": 0, "nutrient.protein": 0},
            }
            for m in ("breakfast", "lunch", "dinner", "snack")
        }
        for item in items.get("products", []):
            n = PRODUCTS[item["product_id"]]["nutrients"]
            for key in ("energy.energy", "nutrient.carb", "nutrient.fat", "nutrient.protein"):
                meals[item["daytime"]]["nutrients"][key] += n.get(key, 0) * item["amount"]
        for item in items.get("simple_products", []):
            for key, value in item["nutrients"].items():
                meals[item["daytime"]]["nutrients"][key] += value
        if items.get("recipe_portions"):
            meals["lunch"]["nutrients"]["energy.energy"] += RECIPE_KCAL
            meals["lunch"]["nutrients"]["nutrient.protein"] += 20
        for meal in meals.values():  # YAZIO rounds to whole numbers
            meal["nutrients"] = {k: round(v) for k, v in meal["nutrients"].items()}
        meals["breakfast"]["nutrients"]["energy.energy"] += self.summary_shift
        return {"meals": meals, "steps": 0, "water_intake": 0}

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        path, query = request.url.path, parse_qs(request.url.query.decode())
        if path == "/v15/oauth/token":
            form = parse_qs(request.content.decode())
            if (
                form.get("username") == [EMAIL]
                and form.get("password") == [PASSWORD]
                and form.get("client_id") == ["synthetic-client"]
                and form.get("grant_type") == ["password"]
            ):
                self.tokens += 1
                return httpx.Response(
                    200,
                    json={
                        "access_token": f"t{self.tokens}",
                        "refresh_token": "r",
                        "expires_in": 172800,
                        "token_type": "bearer",
                    },
                )
            return httpx.Response(400, json={"error": "invalid_grant"})
        if request.headers.get("authorization") != f"Bearer t{self.tokens}" or self.expire_next:
            self.expire_next = False
            return httpx.Response(401)
        if path == "/v15/user/consumed-items":
            day = date.fromisoformat(query["date"][0])
            return httpx.Response(
                200, json=self.days.get(day, {"products": [], "simple_products": [], "recipe_portions": []})
            )
        if path.startswith("/v15/products/"):
            return httpx.Response(200, json=PRODUCTS[path.rsplit("/", 1)[1]])
        if path == "/v15/user/widgets/daily-summary":
            return httpx.Response(200, json=self.summary(date.fromisoformat(query["date"][0])))
        return httpx.Response(404)


@pytest.fixture
def yazio(settings):
    settings.KINDLY_YAZIO_CLIENT_ID, settings.KINDLY_YAZIO_CLIENT_SECRET = "synthetic-client", "synthetic-secret"
    server = FakeYazio()
    adapter = YazioAdapter(transport=httpx.MockTransport(server.handle))
    adapter.limiter = None
    adapter.server = server
    return adapter


def window(first: date, days: int) -> FetchRequest:
    start = datetime.combine(first, datetime.min.time(), tzinfo=TZ)
    return FetchRequest("diary", Strategy.TIME_WINDOW, start=start, end=start + timedelta(days=days))


def test_a_day_has_its_entries_with_nutrients_from_the_products(yazio):
    day = yazio.day(CREDS, date(2026, 11, 29))
    oats, milk, stew = day["entries"]
    assert oats["name"] == "Synthetic Oats" and oats["amount"] == "60 g" and oats["meal"] == "Breakfast"
    assert oats["time"] == "07:45" and oats["kcal"] == pytest.approx(222) and oats["fibre"] == pytest.approx(6)
    assert milk["amount"] == "200 ml" and milk["kcal"] == pytest.approx(128)
    assert stew["meal"] == "Dinner" and stew["kcal"] == 650 and stew["amount"] == ""
    assert day["totals"]["kcal"] == pytest.approx(1000) and day["totals"]["protein"] == pytest.approx(54.9)


def test_recipes_count_with_yazio_energy_per_meal(yazio):
    day = yazio.day(CREDS, date(2026, 11, 30))
    assert day["entries"] == [
        {"name": "Recipes", "amount": "", "meal": "Lunch", "time": "", "kcal": 480, "fat": 0, "carbs": 0, "protein": 20}
    ]


def test_numbers_that_do_not_add_up_are_never_stored(yazio):
    yazio.server.summary_shift = 150  # YAZIO counts more than our entries, without a recipe
    with pytest.raises(InvalidResponse, match="changed its interface"):
        yazio.day(CREDS, date(2026, 11, 29))


def test_it_signs_in_once_reads_each_product_once_and_again_when_the_token_ended(yazio):
    yazio.fetch(CREDS, window(date(2026, 11, 29), 2))
    yazio.fetch(CREDS, window(date(2026, 11, 29), 1))
    server = yazio.server
    assert server.tokens == 1
    assert sum(1 for r in server.requests if "/products/" in r.url.path) == 2
    server.expire_next = True
    yazio.day(CREDS, date(2026, 11, 28))
    assert server.tokens == 2


def test_the_password_goes_only_to_yazio_by_https_and_never_into_the_log(yazio, caplog):
    with caplog.at_level(logging.DEBUG):
        page = yazio.fetch(CREDS, window(date(2026, 11, 28), 3))
    assert all(str(r.url).startswith("https://yzapi.yazio.com/v15/") for r in yazio.server.requests)
    assert PASSWORD not in caplog.text and "t1" not in caplog.text
    keys = {r.key: r for r in page.records}
    assert keys["2026-11-28"].deleted and not keys["2026-11-29"].deleted
    assert keys["2026-11-29"].occurred_tz == "Europe/Berlin" and EMAIL not in str(page.account_id)


def test_a_wrong_password_or_a_missing_setup_is_a_sign_in_problem(yazio, settings):
    with pytest.raises(AuthError, match="rejected"):
        yazio.verify({"username": EMAIL, "password": "wrong"})
    settings.KINDLY_YAZIO_CLIENT_ID = ""
    with pytest.raises(AuthError, match="not set up"):
        YazioAdapter(transport=httpx.MockTransport(yazio.server.handle)).verify(CREDS)


@pytest.fixture
def installed(yazio):
    original = registry.get("yazio")
    registry.register(yazio)
    yield yazio
    registry.register(original)


@pytest.mark.django_db
def test_the_diary_becomes_values_of_the_area_nutrition_and_meals(installed, make_user, caplog, monkeypatch):
    from health import meals
    from sources import sync

    alice = make_user("alice@example.com")
    monkeypatch.setattr(sync.timezone, "now", lambda: datetime(2026, 12, 1, 10, 0, tzinfo=UTC))
    with subject_context(alice.subject_id):
        conn = SourceConnection.objects.create(subject_id=alice.subject_id, source="yazio", initial_depth_days=7)
        kid, ciphertext = crypto.encrypt(CREDS, subject_id=alice.subject_id, connection_id=conn.pk)
        SourceCredential.objects.create(subject_id=alice.subject_id, connection=conn, key_id=kid, ciphertext=ciphertext)
    with caplog.at_level(logging.DEBUG):
        work()
    assert PASSWORD not in caplog.text
    assert all(r.status == "success" for r in runs(alice))
    assert set(records(alice, "diary")) == {"2026-11-29", "2026-11-30"}
    translate(alice)
    values = observations(alice)
    assert "kindly:nutrition.energy" in values and values["kindly:nutrition.energy"].provenance == "app"
    with subject_context(alice.subject_id):
        found = meals.day(alice.subject_id, date(2026, 11, 29))
    assert [m["name"] for m in found["meals"]] == ["Breakfast", "Dinner"]
    assert found["totals"]["kcal"] == pytest.approx(1000)


@pytest.mark.django_db
def test_connecting_explains_how_and_asks_for_consent(make_user):
    from test_sharing import signed_in

    make_user("alice@example.com")
    client = signed_in("alice@example.com")
    url = reverse("sources:connect", args=["yazio"])
    from conftest import source_question

    html = source_question(client, "yazio", "connect")["text"]
    assert "YAZIO" in html and 'name="credential_username"' in html and 'type="password"' in html
    refused = client.post(
        url, {"credential_username": EMAIL, "credential_password": PASSWORD, "initial_depth_days": 90}
    )
    assert refused.status_code == 302 and refused.url == url
    told = client.post(
        "/api/v1/sources/yazio/ask/connect",
        {"values": {"credential_username": EMAIL, "credential_password": PASSWORD, "initial_depth_days": "90"}},
        content_type="application/json",
    ).json()
    assert [f["name"] for f in told["page"]["form"]["fields"] if f["errors"]] == ["risk"]
    assert PASSWORD not in str(told)
