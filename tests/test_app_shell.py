"""
The app (ADR-0162): the contract between server and app, the shell Django renders for a page of the app, the
service worker and the page without a network. What stays as it was: sign-in, the strict CSP, health data only in
the person's own context.
"""

import json
from pathlib import Path

import pytest
from django.urls import reverse

from conftest import login

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.django_db


def test_the_contract_in_the_repository_is_the_one_the_code_gives():
    from api.management.commands.api_schema import schema_text

    assert (ROOT / "shared/openapi.json").read_text(encoding="utf-8") == schema_text(), (
        "the API changed: run `manage.py api_schema > shared/openapi.json`, then `npm run gen` in frontend/"
    )


def test_the_addresses_of_the_app_in_the_repository_are_the_ones_the_urls_give():
    from api.management.commands.app_routes import routes_text

    assert (ROOT / "shared/routes.json").read_text(encoding="utf-8") == routes_text(), (
        "a page moved to the app or back: run `manage.py app_routes > shared/routes.json`"
    )
    assert {"path": "/values/nights/$day/", "frame": "night"} in json.loads(routes_text())


def test_every_call_of_the_api_needs_the_session():
    from api.root import api

    schema = api.get_openapi_schema()
    for path, methods in schema["paths"].items():
        for method, operation in methods.items():
            assert operation.get("security"), f"{method} {path} is open"


def test_the_shell_is_for_signed_in_people_and_loads_the_program_without_inline_code(client, make_user):
    url = reverse("health:night", args=["2026-12-10"])
    assert client.get(url).status_code == 302  # to the sign-in
    make_user("alice@example.com")
    login(client, "alice@example.com")
    page = client.get(url)
    html = page.content.decode()
    assert page.status_code == 200 and 'id="app"' in html and 'id="app-boot"' in html
    assert 'type="module" src="/static/app/assets/main-' in html
    assert "style=" not in html.split("<main", 1)[1]  # the CSP allows no inline styles
    boot = json.loads(html.split('id="app-boot" type="application/json">', 1)[1].split("</script>", 1)[0])
    assert boot["language"] == "de" and boot["formal"] is False and boot["time_zone"] == "Europe/Berlin"
    assert boot["csrf"] and boot["frame"] == "night"
    assert "no-store" in page["Cache-Control"]
    csp = page["Content-Security-Policy"]
    assert "manifest-src 'self'" in csp and "script-src 'self'" in csp and "unsafe-inline" not in csp


def test_the_formal_address_reaches_the_app(client, make_user):
    user = make_user("doc@example.com")
    user.address = "sie"
    user.save()
    login(client, "doc@example.com")
    html = client.get(reverse("health:night", args=["2026-12-10"])).content.decode()
    assert '"formal": true' in html


def test_the_service_worker_covers_the_site_and_keeps_only_the_program(client):
    worker = client.get("/sw.js")
    assert worker.status_code == 200 and worker["Content-Type"].startswith("text/javascript")
    assert worker["Cache-Control"] == "no-cache"
    text = worker.content.decode()
    assert "/static/app/assets/" in text and "/offline/" in text and "/offline/app/" in text
    assert "/api/" not in text and text.count("cache.put(") == 1  # never an answer of the API: listed files only
    assert "__RELEASE__" not in text and "__STATIC__" not in text and "/static/css/kindly.css" in text


def test_the_page_without_a_network_is_public_and_holds_no_data(client, settings):
    settings.KINDLY_CRISIS_HINTS = True  # the crisis hints, when switched on
    page = client.get(reverse("offline"))
    html = page.content.decode()
    assert page.status_code == 200 and "Keine Verbindung" in html and "0800 111 0 111" in html


def test_the_api_answers_only_the_signed_in_person(client, make_user):
    assert client.get("/api/v1/health/nights/2026-12-10").status_code == 401
    make_user("alice@example.com")
    login(client, "alice@example.com")
    found = client.get("/api/v1/health/nights/2026-12-10")
    assert found.status_code == 200 and found.json()["empty"] is True and found.json()["day"] == "2026-12-10"
    assert int(found["X-Session-Left"]) > 60  # the page sets its session warning by it
    assert client.get("/api/v1/health/nights/heute").status_code == 422


def test_xml_from_outside_may_not_declare_entities():
    from core import safexml

    assert safexml.fromstring(b"<a><b>1</b></a>").find("b").text == "1"
    bomb = b'<?xml version="1.0"?><!DOCTYPE a [<!ENTITY x "xxxxxxxxxx"><!ENTITY y "&x;&x;&x;">]><a>&y;</a>'
    with pytest.raises(safexml.EntitiesForbidden):
        safexml.fromstring(bomb)
    with pytest.raises(safexml.EntitiesForbidden):
        safexml.fromstring("<a/>".encode("utf-16"))


def test_a_changing_call_needs_the_csrf_value(make_user):
    from django.test import Client

    make_user("alice@example.com")
    strict = Client()
    login(strict, "alice@example.com")
    strict.handler.enforce_csrf_checks = True
    body = {"record": 1, "members": [1, 2]}
    refused = strict.post("/api/v1/health/nights/separate", body, content_type="application/json")
    assert refused.status_code == 403
    page = strict.get(reverse("health:nights")).content.decode()
    boot = json.loads(page.split('id="app-boot" type="application/json">', 1)[1].split("</script>", 1)[0])
    assert boot["icons"].startswith("/static/icons/sprite") and boot["frame"] == "night"
    known = strict.post(
        "/api/v1/health/nights/separate", body, content_type="application/json", headers={"X-CSRFToken": boot["csrf"]}
    )
    assert known.status_code == 404  # past the check; the recording is not this person's


def test_the_list_of_nights_and_a_night_share_a_frame():
    from api.management.commands.app_routes import routes_text

    assert {"path": "/values/nights/", "frame": "night"} in json.loads(routes_text())


def test_a_call_tells_only_what_it_said_itself(rf):
    """core/said.py: a message that waited from before is a page's to show, not the answer of a later call."""
    from django.contrib import messages
    from django.contrib.messages.storage.fallback import FallbackStorage
    from django.contrib.sessions.backends.signed_cookies import SessionStore
    from django.utils.html import format_html

    from core.said import outcome

    request = rf.post("/api/v1/x")
    request.session = SessionStore()
    request._messages = FallbackStorage(request)
    assert outcome(request) == {"saved": True, "said": []}
    messages.success(request, "Saved.")
    messages.warning(request, format_html('Help: <a href="tel:{}">112</a>', "112"))
    told = outcome(request)
    assert told["saved"] is True and told["said"][0] == {
        "level": "success",
        "text": "Saved.",
        "html": False,
        "field": None,
    }
    assert told["said"][1]["html"] is True and 'href="tel:112"' in told["said"][1]["text"]
    assert outcome(request)["said"] == []  # taken out: nothing is told twice
    messages.error(request, "No.")
    assert outcome(request)["saved"] is False


def test_a_name_in_the_contract_means_one_shape():
    """Two schemas of the same name in different apps would become one in the contract (the later wins) and change
    what the other call's types say: a name is used once, or for the very same fields."""
    import importlib
    import inspect

    from ninja import Schema

    seen: dict[str, tuple[str, dict]] = {}
    for module in (
        "core.said",
        "careplan.api",
        "consumption.api",
        "contacts.api",
        "documents.api",
        "energy.api",
        "focus.api",
        "glucose.api",
        "goals.api",
        "headache.api",
        "illness.api",
        "health.api",
        "home.api",
        "meds.api",
        "mind.api",
        "planner.api",
        "questionnaires.api",
        "recovery.api",
        "reminders.api",
        "selfcare.api",
        "analysis.api",
        "sharing.api",
        "modules.api",
        "offline.api",
        "sources.api",
        "shifts.api",
        "visit.api",
        "women.api",
    ):
        for name, found in inspect.getmembers(importlib.import_module(module), inspect.isclass):
            if not issubclass(found, Schema) or found is Schema:
                continue
            fields = {key: str(field.annotation) for key, field in found.model_fields.items()}
            if name in seen and seen[name][0] != found.__module__:
                assert seen[name][1] == fields, f"{name}: {seen[name][0]} and {found.__module__} differ"
            seen.setdefault(name, (found.__module__, fields))
