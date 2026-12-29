"""
Reading a package and looking up the active ingredient (ADR-0065): the
worker reads the photo and searches the web (Kagi), the person taps and
takes over. The search is faked; all names synthetic.
"""

import io

import httpx
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image, ImageDraw, ImageFont

from conftest import db_role, med_form, meds_page, report_page
from core.rls import subject_context
from meds import lookup, reading
from meds.models import Medication, MedicationLookup, MedicationPhoto
from meds.service import text
from test_sharing import signed_in

pytestmark = pytest.mark.django_db

RESULTS = {
    "meta": {"ms": 300},
    "data": {
        "search": [
            {
                "url": "https://example.org/a",
                "title": "Synthetamol 50 mg Filmtabletten - Beipackzettel",
                "snippet": "Wirkstoff: Synthetamolum 50 mg. Hilfsstoffe: Lactose",
            },
            {
                "url": "https://example.org/b",
                "title": "Synthetamol 50 mg | Apotheke",
                "snippet": "Wirkstoffe: Synthetamolum &amp; weitere. PZN 123",
            },
            {"url": "https://example.org/c", "title": "Something else", "snippet": "enthält Lactose"},
        ]
    },
}


def _package() -> bytes:
    image = Image.new("RGB", (1200, 700), "white")
    draw = ImageDraw.Draw(image)
    draw.text((80, 120), "Synthetamol", fill="black", font=ImageFont.load_default(size=110))
    draw.text((80, 330), "50 mg Filmtabletten", fill="black", font=ImageFont.load_default(size=60))
    out = io.BytesIO()
    image.save(out, "JPEG", quality=95)
    return out.getvalue()


@pytest.fixture
def alice(make_user):
    return make_user("alice@example.com", modules=["diary", "visit", "meds"])


@pytest.fixture
def client(alice):
    return signed_in("alice@example.com")


def test_suggest_takes_what_the_results_agree_on():
    found = lookup.suggest(
        [
            {"title": r["title"], "url": r["url"], "text": r["snippet"].replace("&amp;", "&")}
            for r in RESULTS["data"]["search"]
        ]
    )
    assert found["active"] == "Synthetamolum" and found["strength"] == "50 mg"
    assert [s["url"] for s in found["sources"]] == ["https://example.org/a", "https://example.org/b"]
    assert (
        lookup.suggest([{"title": "x", "url": "u", "text": "Wirkstoff: Colecalciferol (Vitamin D3), 1000 IE"}])[
            "active"
        ]
        == "Colecalciferol (Vitamin D3)"
    )


def test_a_photo_is_read_and_a_line_taken_as_the_name(client, alice):
    client.post(
        reverse("meds:index"),
        {
            "action": "add",
            "name": "x",
            "time": ["08:00"],
            "form": "tablet",
            "photo": SimpleUploadedFile("p.jpg", _package(), "image/jpeg"),
        },
    )
    with db_role("kindly_worker"):
        assert reading.process_pending() == 1
    with subject_context(alice.subject_id):
        med = Medication.objects.get()
        assert MedicationPhoto.objects.get().reading["status"] == "done"
    form = client.get(f"/api/v1/meds/{med.uid}").json()
    assert form["reading"] == "done" and "Synthetamol" in form["lines"]
    client.post(reverse("meds:index"), {"action": "take_line", "uid": str(med.uid), "line": "Synthetamol"})
    with subject_context(alice.subject_id):
        assert text(Medication.objects.get())["name"] == "Synthetamol"


def test_looking_up_sends_only_the_name_and_suggests(client, alice, monkeypatch, settings):
    settings.KINDLY_KAGI_API_KEY = "synthetic-key"
    sent = {}

    def fake_post(request):
        import json as _json

        sent.update(url=str(request.url), json=_json.loads(request.content), headers=dict(request.headers))
        sent["headers"]["Authorization"] = request.headers.get("Authorization")
        return httpx.Response(200, json=RESULTS)

    monkeypatch.setattr(lookup, "TRANSPORT", httpx.MockTransport(fake_post))
    client.post(
        reverse("meds:index"),
        {"action": "add", "name": "Synthetamol", "strength": "50 mg", "time": ["08:00"], "form": "tablet"},
    )
    with subject_context(alice.subject_id):
        med = Medication.objects.get()
    client.post(reverse("meds:index"), {"action": "lookup", "uid": str(med.uid)})
    with subject_context(alice.subject_id):
        assert b"Synthetamol" not in str(MedicationLookup.objects.get().box).encode()  # stored encrypted
    with db_role("kindly_worker"):
        assert reading.process_pending() == 1
    assert (
        sent["json"]["query"] == "Synthetamol 50 mg Wirkstoff"
        and sent["headers"]["Authorization"] == "Bearer synthetic-key"
    )
    assert "alice" not in str(sent)
    form = client.get(f"/api/v1/meds/{med.uid}").json()
    assert form["lookup"]["status"] == "found" and form["lookup"]["active"] == "Synthetamolum"
    assert (
        form["lookup"]["sources"][0]["url"] == "https://example.org/a" and form["lookup_query"] == "Synthetamol 50 mg"
    )
    client.post(reverse("meds:index"), {"action": "take_lookup", "uid": str(med.uid)})
    with subject_context(alice.subject_id):
        assert text(Medication.objects.get())["active"] == "Synthetamolum"
    assert '"active": "Synthetamolum"' in meds_page(client)


def test_without_a_key_the_person_is_told(client, alice, settings):
    settings.KINDLY_KAGI_API_KEY = ""
    client.post(reverse("meds:index"), {"action": "add", "name": "Synthetamol", "time": ["08:00"], "form": "tablet"})
    with subject_context(alice.subject_id):
        med = Medication.objects.get()
    client.post(reverse("meds:index"), {"action": "lookup", "uid": str(med.uid)})
    with db_role("kindly_worker"):
        reading.process_pending()
    assert '"status": "unavailable"' in med_form(client, med.uid)  # the page says: not set up yet


def test_the_active_ingredient_is_shared_with_the_name(client, alice):
    client.post(
        reverse("meds:index"),
        {
            "action": "add",
            "name": "Synthetamol",
            "active": "Synthetamolum",
            "time": ["08:00"],
            "form": "tablet",
            "remind": "on",
        },
    )
    page = report_page(client)
    assert "Synthetamol" in page and "Wirkstoff: Synthetamolum" in page


def test_the_largest_print_comes_first():
    rows = [
        "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext",
        "5\t1\t1\t1\t1\t1\t0\t0\t400\t30\t90\tNahrungsergänzungsmittel",
        "5\t1\t2\t1\t1\t1\t0\t0\t300\t90\t95\tSynthevit",
        "5\t1\t2\t1\t1\t2\t0\t0\t80\t88\t93\tD3",
        "5\t1\t3\t1\t1\t1\t0\t0\t80\t20\t12\t%&§",
    ]
    assert reading.lines_of("\n".join(rows)) == ["Synthevit D3", "Nahrungsergänzungsmittel"]


# --- The barcode (ADR-0174, request, 2026-12-13: "Barcode"; "über Kagi … mit einer einfachen Suche ohne KI") ---------

PZN_RESULTS = {
    "data": {
        "search": [
            {
                "url": "https://example.org/shop",
                "title": "Synthetamol 50 mg Filmtabletten, 20 St. - Shop-Apotheke",
                "snippet": "PZN 01234567. Wirkstoff: Synthetamolum. Filmtabletten",
            },
            {
                "url": "https://example.org/other",
                "title": "Synthetamol 50 mg Filmtabletten 20 St | Versandapotheke",
                "snippet": "Synthetamol 50 mg Filmtabletten (PZN 01234567)",
            },
        ]
    }
}


def test_the_pzn_is_found_in_every_barcode_of_a_german_package():
    assert lookup.pzn_of("-01234567") == "01234567"  # Code 39
    assert lookup.pzn_of("1234567") == "01234567"  # an old seven-digit PZN
    assert lookup.pzn_of("9N1101234567421D1234\x1d1712312510ABC") == "01234567"  # securPharm, PPN
    assert lookup.pzn_of("010415001234567817271231") == "01234567"  # GS1 with the NTIN
    assert lookup.pzn_of("4006381333931") == ""  # an EAN of something else
    assert lookup.pzn_of("") == ""


def test_a_barcode_fills_the_form_with_a_plain_search(client, alice, monkeypatch, settings):
    settings.KINDLY_KAGI_API_KEY = "synthetic-key"
    sent = []

    def fake_post(request):
        import json as _json

        sent.append(_json.loads(request.content)["query"])
        return httpx.Response(200, json=PZN_RESULTS)

    monkeypatch.setattr(lookup, "TRANSPORT", httpx.MockTransport(fake_post))
    started = client.post("/api/v1/meds/barcode", {"code": "-01234567"}, content_type="application/json").json()
    assert started["status"] == "pending" and started["pzn"] == "01234567" and started["name"] == ""
    with subject_context(alice.subject_id):
        assert b"01234567" not in str(MedicationLookup.objects.get().box).encode()  # stored encrypted
        assert not Medication.objects.exists()  # nothing is saved before the person saves the form
    with db_role("kindly_worker"):
        assert reading.process_pending() == 1
    assert sent == ["PZN 01234567"]  # only the number leaves kindly
    found = client.get(f"/api/v1/meds/product/{started['uid']}").json()
    assert found["status"] == "found"
    assert (found["name"], found["strength"], found["form"], found["active"]) == (
        "Synthetamol",
        "50 mg",
        "tablet",
        "Synthetamolum",
    )
    assert found["sources"][0]["url"] == "https://example.org/shop"

    nothing = client.post("/api/v1/meds/barcode", {"code": "no code"}, content_type="application/json").json()
    assert nothing["uid"] is None and nothing["status"] == "none"
    assert client.get("/api/v1/meds/product/00000000-0000-0000-0000-000000000000").status_code == 404


def test_a_photo_of_the_front_is_read_here_and_its_name_searched(client, alice, monkeypatch, settings):
    """request, 2026-12-13: "Medikamente sollen auch via Foto, OCR und Kagi eingetragen werden"."""
    settings.KINDLY_KAGI_API_KEY = "synthetic-key"
    sent = []

    def fake_post(request):
        import json as _json

        sent.append(_json.loads(request.content)["query"])
        return httpx.Response(200, json=PZN_RESULTS)

    monkeypatch.setattr(lookup, "TRANSPORT", httpx.MockTransport(fake_post))
    upload = SimpleUploadedFile("front.jpg", _package(), content_type="image/jpeg")
    started = client.post("/api/v1/meds/package", {"photo": upload}).json()
    assert started["status"] == "pending" and started["uid"]
    with db_role("kindly_worker"):
        assert reading.process_pending() == 1
    found = client.get(f"/api/v1/meds/product/{started['uid']}").json()
    assert found["status"] == "found" and found["lines"][0] == "Synthetamol"
    assert (found["name"], found["strength"], found["form"], found["active"]) == (
        "Synthetamol",
        "50 mg",
        "tablet",
        "Synthetamolum",
    )
    assert sent == ["Synthetamol 50 mg"]  # only what was read on the package, nothing about the person
    with subject_context(alice.subject_id):
        assert "image" not in str(MedicationLookup.objects.get().box)  # the photo is gone once read
        assert not Medication.objects.exists()


def test_without_the_search_the_photo_still_fills_what_it_read(client, alice, settings):
    settings.KINDLY_KAGI_API_KEY = ""
    upload = SimpleUploadedFile("front.jpg", _package(), content_type="image/jpeg")
    started = client.post("/api/v1/meds/package", {"photo": upload}).json()
    with db_role("kindly_worker"):
        reading.process_pending()
    found = client.get(f"/api/v1/meds/product/{started['uid']}").json()
    assert found["status"] == "found" and found["name"] == "Synthetamol" and found["strength"] == "50 mg"
    assert found["sources"] == []
    refused = client.post(
        "/api/v1/meds/package", {"photo": SimpleUploadedFile("x.jpg", b"no picture", content_type="image/jpeg")}
    ).json()
    assert refused["uid"] is None and refused["status"] == "refused"
