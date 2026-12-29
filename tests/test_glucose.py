"""
Glucose next to sleep, training and meals (Zielgruppen Z11, ADR-0133): behind KINDLY_GLUCOSE; LibreView as a file,
Dexcom through the official API (sandbox); the own target range; no advice, no warnings. Synthetic data only.
"""

from datetime import timedelta

import httpx
import pytest
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from conftest import app_page, login, report_page

pytestmark = pytest.mark.django_db(databases=["default", "data"])

CSV_DE = """Glukosewerte,Erstellt am,09-12-2026 08:00 UTC,Erstellt von,Synthetic
Gerät,Seriennummer,Gerätezeitstempel,Aufzeichnungstyp,Glukosewert-Verlauf mg/dL,Glukose-Scan mg/dL
FreeStyle LibreLink,SYN-0001,08-12-2026 07:00,0,95,
FreeStyle LibreLink,SYN-0001,08-12-2026 07:15,0,180,
FreeStyle LibreLink,SYN-0001,08-12-2026 07:20,1,,150
FreeStyle LibreLink,SYN-0001,09-12-2026 07:00,0,110,
"""


class _Archive:
    def __init__(self, files):
        self.files = files
        self.paths = list(files)

    def read(self, path):
        return self.files[path]


def test_the_libreview_export_becomes_days():
    from health.glucose import day_result
    from sources.libreview.source import LibreViewSource

    source = LibreViewSource()
    assert source.single_file(CSV_DE.encode()) == "libreview.csv"
    found = source.import_archive(_Archive({"x.csv": CSV_DE.encode()}), "Europe/Berlin")
    assert found.account_id == "SYN-0001"
    days = {r.key: r.payload for r in found.records["glucose"]}
    assert days["2026-12-08"]["values"] == [["07:00", 95.0], ["07:15", 180.0], ["07:20", 150.0]]
    result = day_result(days["2026-12-08"])
    assert {o.concept: o.value for o in result.observations} == {
        "kindly:glucose.mean": 141.7,
        "kindly:glucose.min": 95.0,
        "kindly:glucose.max": 180.0,
    }


def test_dexcom_exchanges_renews_and_fetches(settings):
    from datetime import UTC, datetime

    from sources.adapters import FetchRequest, Strategy
    from sources.dexcom.adapter import DexcomAdapter

    settings.KINDLY_DEXCOM_CLIENT_ID, settings.KINDLY_DEXCOM_CLIENT_SECRET = "synthetic-id", "synthetic-secret"
    calls = []

    def handler(request):
        calls.append(request.url.path)
        if request.url.path == "/v2/oauth2/token":
            form = dict(x.split("=") for x in request.content.decode().split("&"))
            assert form["client_secret"] == "synthetic-secret"
            return httpx.Response(
                200, json={"access_token": "a" + form["grant_type"][:3], "refresh_token": "r", "expires_in": 7200}
            )
        assert request.headers["Authorization"].startswith("Bearer a")
        return httpx.Response(
            200,
            json={
                "records": [
                    {"displayTime": "2026-12-08T07:00:00", "value": 101},
                    {"displayTime": "2026-12-08T07:05:00", "value": 105},
                    {"displayTime": "2026-12-09T00:05:00", "value": 99},
                ]
            },
        )

    now = [1_000_000.0]
    adapter = DexcomAdapter(transport=httpx.MockTransport(handler), now=lambda: now[0])
    adapter.throttle = lambda: None
    url = adapter.authorize_url("https://kindly.example/return", "state1")
    assert url.startswith("https://sandbox-api.dexcom.com/v2/oauth2/login?") and "offline_access" in url
    creds = adapter.verify({"code": "c", "redirect_uri": "https://kindly.example/return"}).credentials
    assert creds["access_token"] == "aaut" and creds["expires_at"] == 1_007_200
    now[0] += 8000  # the access token ran out: renewed before fetching, the new one goes back to the worker
    page = adapter.fetch(
        creds,
        FetchRequest(
            "egvs",
            Strategy.TIME_WINDOW,
            start=datetime(2026, 12, 8, tzinfo=UTC),
            end=datetime(2026, 12, 10, tzinfo=UTC),
        ),
    )
    assert page.credentials["access_token"] == "aref"
    assert [r.key for r in page.records] == ["2026-12-08", "2026-12-09"]
    assert page.records[0].payload["values"] == [["07:00", 101], ["07:05", 105]]


def test_off_by_default_and_with_the_switch_the_own_range(make_user, settings):
    from conftest import db_role
    from core.modules import offered_packages
    from core.rls import ensure_subject, subject_context
    from modules import service
    from sources.models import RawRecord
    from sources.sync import payload_hash

    assert not settings.KINDLY_GLUCOSE and "glucose" not in offered_packages()
    user = make_user("glu@example.com", modules=["diary", "glucose"])
    client = Client()
    login(client, "glu@example.com")
    assert client.get(reverse("glucose:index")).status_code in (302, 404)
    settings.KINDLY_GLUCOSE = True
    ensure_subject(user.subject_id)
    with subject_context(user.subject_id):
        service.add_package(user, "glucose")
    day = timezone.localdate() - timedelta(days=1)
    payload = {
        "day": day.isoformat(),
        "unit": "mg/dL",
        "values": [["07:00", 90], ["08:00", 200], ["09:00", 120], ["10:00", 140]],
    }
    with db_role("kindly_worker"), subject_context(user.subject_id):
        RawRecord.objects.create(
            subject_id=user.subject_id,
            source="libreview",
            external_account_id="SYN-0001",
            data_type="glucose",
            source_key=day.isoformat(),
            payload=payload,
            payload_sha256=payload_hash(payload),
            first_seen_at=timezone.now(),
            last_seen_at=timezone.now(),
        )
    client.post(reverse("glucose:index"), {"low": "70", "high": "180"})
    page = app_page(client, "glucose:index", "/api/v1/glucose")
    assert '"inside": "75 %"' in page and '"low": "70"' in page and '"high": "180"' in page
    refused = client.put("/api/v1/glucose/range", {"low": "200", "high": "100"}, content_type="application/json")
    assert refused.json()["saved"] is False
    for word in ("Unterzucker", "Insulin spritzen", "Vorhersage:"):
        assert word not in page
    report = report_page(client, "?for=diabetology")
    assert "Bogen für die Diabetologie" in report and "70–180" in report
