"""
Documents (ADR-0044): encrypted storage, only PDF/JPEG/PNG, photos without
metadata; laboratory values read in the worker (text PDF, OCR), confirmed by
the person; documents shared by kind or one by one with accounts only.
All values synthetic.
"""

import io
from datetime import date

import pytest
from django.urls import reverse

from conftest import db_role
from core.rls import subject_context
from documents import labread
from documents.models import Document
from health.models import Concept, Observation
from sharing.context import claim_shares
from test_sharing import signed_in

pytestmark = pytest.mark.django_db

REPORT = [
    "Synthetisches Labor - Befund",
    "Probenentnahme: 03.11.2026",
    "Hämoglobin 13,8 g/dl 12,0 - 16,0",
    "HbA1c 5,4 % 4,0 - 6,0",
    "TSH basal 2,10 mU/l 0,27 - 4,20",
    "Kreatinin 0,9 mg/dl < 1,2",
    "Gamma-GT 31 U/l < 60",
    "Unbekannter Wert 12 xy",
]


def pdf(lines) -> bytes:
    """A minimal PDF with one page of text (Helvetica, WinAnsi)."""
    text = (
        "BT /F1 11 Tf 50 780 Td 14 TL "
        + " ".join(f"({line.replace('(', '').replace(')', '')}) '" for line in lines)
        + " ET"
    )
    stream = text.encode("cp1252")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 5 0 R >> >> "
        b"/Contents 4 0 R >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    ]
    out = io.BytesIO()
    out.write(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(out.tell())
        out.write(f"{number} 0 obj\n".encode() + body + b"\nendobj\n")
    xref = out.tell()
    out.write(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for offset in offsets:
        out.write(f"{offset:010d} 00000 n \n".encode())
    out.write(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return out.getvalue()


def photo() -> bytes:
    from PIL import Image

    image = Image.new("RGB", (40, 30), "white")
    exif = Image.Exif()
    exif[0x0132] = "2026:11:03 10:00:00"  # DateTime
    out = io.BytesIO()
    image.save(out, "JPEG", exif=exif)
    return out.getvalue()


@pytest.fixture
def alice(make_user):
    return make_user("alice@example.com")


@pytest.fixture
def client(alice):
    return signed_in("alice@example.com")


def upload(client, data, name="report.pdf", category="lab", **extra):
    from django.core.files.uploadedfile import SimpleUploadedFile

    return client.post(
        reverse("documents:index"), {"file": SimpleUploadedFile(name, data), "category": category, **extra}, follow=True
    )


def documents_of(user):
    with subject_context(user.subject_id):
        return list(Document.objects.all())


def test_documents_are_encrypted_and_only_known_types_are_taken(client, alice):
    upload(client, pdf(REPORT), title="Synthetic blood count")
    [document] = documents_of(alice)
    assert b"Kreatinin" not in bytes(document.content) and document.mime == "application/pdf"
    response = client.get(reverse("documents:file", args=[document.uid]))
    assert response["Content-Disposition"].startswith("attachment")  # a PDF never opens inside kindly
    assert "sandbox" in response["Content-Security-Policy"] and b"Kreatinin" in response.content
    assert (
        "PDF-, JPEG- oder PNG-Datei" in upload(client, b"<html><script>", name="x.pdf").content.decode()
    )  # refused, and said
    assert len(documents_of(alice)) == 1


def test_photos_lose_their_metadata(client, alice):
    from PIL import Image

    upload(client, photo(), name="photo.jpg", category="other")
    [document] = documents_of(alice)
    data = client.get(reverse("documents:file", args=[document.uid])).content
    assert not Image.open(io.BytesIO(data)).getexif()


def test_the_parser_finds_values_units_and_ranges():
    concepts = {c.code: c for c in Concept.objects.filter(domains__contains=["lab"], kind="quantity")}
    found = labread.parse("\n".join(REPORT), concepts)
    by_code = {i["code"]: i for i in found["items"]}
    assert found["sampled_on"] == "2026-11-03"
    assert by_code["loinc:718-7"]["value"] == 13.8 and by_code["loinc:718-7"]["unit"] == "g/dL"
    assert (by_code["loinc:718-7"]["low"], by_code["loinc:718-7"]["high"]) == (12.0, 16.0)
    assert by_code["loinc:4548-4"]["value"] == 5.4  # HbA1c, not taken for haemoglobin
    assert by_code["loinc:3016-3"]["unit"] == "m[IU]/L" and by_code["loinc:3016-3"]["unit_ok"]
    assert by_code["loinc:2160-0"]["high"] == 1.2 and by_code["loinc:2160-0"]["low"] is None
    assert by_code["loinc:2324-2"]["value"] == 31
    assert len(found["items"]) == 5


def test_counts_per_microlitre_are_recognised():
    concepts = {c.code: c for c in Concept.objects.filter(domains__contains=["lab"], kind="quantity")}
    for line in (
        "Leukozyten 5920 /\u03bcl 3500 - 9800",
        "Leukozyten 5920 /\u00b5l 3500 - 9800",
    ):  # Greek mu, micro sign
        [item] = labread.parse(line, concepts)["items"]
        assert item["unit"] == "/uL" and item["unit_ok"] and item["plausible"]
        assert (item["low"], item["high"]) == (3500, 9800)
    assert Concept.objects.get(code="loinc:6690-2").to_canonical(5920, "/uL") == pytest.approx(5.92)


def test_a_report_is_read_in_the_worker_and_taken_over_by_the_person(client, alice):
    upload(client, pdf(REPORT))
    [document] = documents_of(alice)
    assert document.extraction == {"status": "pending"}
    with db_role("kindly_worker"):
        assert labread.process_pending() == 1
    [document] = documents_of(alice)
    assert document.extraction["status"] == "found" and document.extraction["method"] == "text"
    assert b'id="app"' in client.get(reverse("documents:detail", args=[document.uid])).content  # a page of the app
    shown = client.get(f"/api/v1/documents/{document.uid}").json()
    assert "Hämoglobin" in [f["name"] for f in shown["found"]] and shown["sampled"] == "2026-11-03"
    assert shown["status"] == "found" and shown["scanned"] is False and all(f["line"] for f in shown["found"])
    items = document.extraction["items"]
    data = {"action": "take", "sampled_on": "2026-11-03"}
    for index, item in enumerate(items):
        data.update(
            {
                f"take-{index}": "on",
                f"value-{index}": str(item["value"]),
                f"unit-{index}": item["unit"],
                f"low-{index}": item["low"] or "",
                f"high-{index}": item["high"] or "",
            }
        )
    client.post(reverse("documents:detail", args=[document.uid]), data)
    with subject_context(alice.subject_id):
        values = {o.concept_id: o.value for o in Observation.objects.filter(day=date(2026, 11, 3))}
    assert values["loinc:718-7"] == pytest.approx(13.8) and values["loinc:2324-2"] == 31
    assert documents_of(alice)[0].extraction["status"] == "taken"
    # afterwards (request, 2026-12-07: what was taken is shown, can be changed, removed and taken again
    shown = client.get(f"/api/v1/documents/{document.uid}").json()
    assert [f["taken"] for f in shown["found"]] == [True] * len(items) and shown["status"] == "taken"
    hb = next(i for i, item in enumerate(items) if item["code"] == "loinc:718-7")
    changed = {**data, f"value-{hb}": "14,1"}
    other = next(i for i, item in enumerate(items) if item["code"] == "loinc:2324-2")
    changed.pop(f"take-{other}")
    client.post(reverse("documents:detail", args=[document.uid]), changed)
    with subject_context(alice.subject_id):
        values = {o.concept_id: o.value for o in Observation.objects.filter(day=date(2026, 11, 3))}
    assert values["loinc:718-7"] == pytest.approx(14.1) and "loinc:2324-2" not in values
    client.post(reverse("documents:detail", args=[document.uid]), data)  # taken again
    with subject_context(alice.subject_id):
        values = {o.concept_id: o.value for o in Observation.objects.filter(day=date(2026, 11, 3))}
    assert values["loinc:718-7"] == pytest.approx(13.8) and values["loinc:2324-2"] == 31
    assert f"{len(items)} von {len(items)}" in client.get(f"/api/v1/documents/{document.uid}").json()["taken"]


def test_a_scan_is_read_by_ocr():
    from PIL import Image, ImageDraw, ImageFont

    image = Image.new("L", (1400, 300), 255)
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=40)
    draw.text((30, 40), "Kalium 4,2 mmol/l 3,5 - 5,1", fill=0, font=font)
    draw.text((30, 140), "Natrium 140 mmol/l 135 - 145", fill=0, font=font)
    out = io.BytesIO()
    image.save(out, "PNG")
    text, method = labread.text_of(out.getvalue(), "image/png")
    concepts = {c.code: c for c in Concept.objects.filter(domains__contains=["lab"], kind="quantity")}
    found = {i["code"]: i["value"] for i in labread.parse(text, concepts)["items"]}
    assert method == "ocr" and found.get("loinc:2823-3") == 4.2 and found.get("loinc:2951-2") == 140


def test_documents_are_shared_by_kind_or_one_by_one_with_accounts_only(client, alice, make_user):
    upload(client, pdf(REPORT), title="Synthetic lab")
    upload(client, photo(), name="letter.jpg", category="letter", title="Synthetic letter")
    upload(client, photo(), name="other.jpg", category="other", title="Synthetic other")
    lab, letter, other = (
        sorted(documents_of(alice), key=lambda d: d.title)[0],
        *[d for d in documents_of(alice) if d.title in ("Synthetic letter",)],
        [d for d in documents_of(alice) if d.title == "Synthetic other"][0],
    )
    doc_account = make_user("doc@example.com", kind="professional")  # only professionals take shares (ADR-0153)
    doc_account.review = "approved"
    doc_account.save()
    client.post(
        reverse("sharing:new") + "?role=doctor",
        {
            "label": "Doctor",
            "email": "doc@example.com",
            "role": "doctor",
            "domains": ["lab"],
            "duration": "0",
            "kind": "account",
            "items": ["values"],
            "consent": "on",
            "official_name": "Alice Example",
            "document_categories": ["lab"],
            "documents": [str(letter.uid)],
        },
    )
    from django.contrib.auth import get_user_model

    doc = get_user_model().objects.get(email="doc@example.com")
    claim_shares(doc)
    reader = signed_in("doc@example.com")
    [s] = reader.get(reverse("care:index")).context["shares"]
    page = reader.get(reverse("care:person", args=[s.pk]) + "?tab=records").content.decode()
    assert "Synthetic lab" in page and "Synthetic letter" in page and "Synthetic other" not in page
    assert reader.get(reverse("care:document", args=[s.pk, letter.uid])).status_code == 200
    assert reader.get(reverse("care:document", args=[s.pk, other.uid])).status_code == 404
    assert lab.title == "Synthetic lab"


def test_earlier_comparison_values_are_matched_or_taken_over(client, alice):
    """request, 2026-12-07: reports print earlier values with their date; existing ones are matched, others taken over."""
    concepts = {c.code: c for c in Concept.objects.filter(domains__contains=["lab"], kind="quantity")}
    [item] = labread.parse("Leukozyten 5920 /\u00b5l 3500 - 9800 5230 20.01.25", concepts)["items"]
    assert item["previous"] == [{"value": 5230, "date": "2025-01-20"}]
    upload(
        client,
        pdf(
            [
                "Synthetic Lab",
                "Entnahme: 03.11.2026",
                "Leukozyten 5920 /\u00b5l 3500 - 9800 5230 20.01.25",
                "Kreatinin 0,9 mg/dl 0,5 - 1,2 1,1 01.06.25",
            ]
        ),
    )
    [document] = documents_of(alice)
    with db_role("kindly_worker"):
        labread.process_pending()
    # an own value already exists for one of the earlier days: matched, not doubled
    client.post(
        reverse("health:lab_new"),
        {"concept": "loinc:2160-0", "value": "1,1", "unit": "mg/dL", "sampled_on": "2025-06-01"},
    )
    [document] = documents_of(alice)
    items = document.extraction["items"]
    data = {"action": "take", "sampled_on": "2026-11-03"}
    for index, item in enumerate(items):
        data.update(
            {
                f"take-{index}": "on",
                f"value-{index}": str(item["value"]),
                f"unit-{index}": item["unit"],
                f"low-{index}": item["low"] or "",
                f"high-{index}": item["high"] or "",
                f"prev-{index}-0": "on",
            }
        )
    earlier = [e for f in client.get(f"/api/v1/documents/{document.uid}").json()["found"] for e in f["earlier"]]
    assert any("alter Vergleichswert" in e["text"] and "schon in kindly" in e["text"] for e in earlier)
    assert {e["state"]: e["choosable"] for e in earlier}.get("same") is False  # shown, not to choose
    client.post(reverse("documents:detail", args=[document.uid]), data)
    with subject_context(alice.subject_id):
        leuko = {o.day: o.value for o in Observation.objects.filter(concept_id="loinc:6690-2")}
        crea = list(Observation.objects.filter(concept_id="loinc:2160-0", day=date(2025, 6, 1)))
    assert leuko[date(2025, 1, 20)] == pytest.approx(5.23) and leuko[date(2026, 11, 3)] == pytest.approx(5.92)
    assert len(crea) == 1  # matched, not entered twice


def test_documents_over_the_api(client, alice, make_user):
    from django.core.files.uploadedfile import SimpleUploadedFile

    def send(method, path, body=None, who=client):
        return getattr(who, method)(f"/api/v1/documents{path}", body or {}, content_type="application/json")

    refused = client.post(
        "/api/v1/documents", {"file": SimpleUploadedFile("x.pdf", b"<html><script>"), "category": "lab"}
    )
    assert refused.json()["saved"] is False and refused.json()["uid"] is None
    assert client.post("/api/v1/documents", {"category": "lab"}).status_code == 422  # no file
    stored = client.post(
        "/api/v1/documents",
        {
            "file": SimpleUploadedFile("Arztbrief_Nachname.pdf", pdf(REPORT)),
            "category": "letter",
            "note": "Synthetic note",
        },
    ).json()
    assert stored["saved"] is True and stored["uid"]
    uid = stored["uid"]
    listed = client.get("/api/v1/documents").json()
    [row] = listed["documents"]
    assert row["uid"] == uid and "Nachname" not in row["title"] and row["title"].startswith("Arztbrief")  # DA-14
    assert {c["key"]: c["count"] for c in listed["categories"]}["letter"] == 1
    assert client.get("/api/v1/documents?category=lab").json()["documents"] == []
    one = client.get(f"/api/v1/documents/{uid}").json()
    assert one["note"] == "Synthetic note" and one["image"] is False and one["status"] == "" and one["found"] == []
    assert one["file"] == reverse("documents:file", args=[uid])
    send("put", f"/{uid}", {"title": "Synthetic letter", "category": "lab", "issued_on": "2026-11-03", "note": ""})
    one = client.get(f"/api/v1/documents/{uid}").json()
    assert one["title"] == "Synthetic letter" and one["status"] == "pending" and one["issued_on"] == "2026-11-03"
    with db_role("kindly_worker"):
        assert labread.process_pending() == 1
    found = client.get(f"/api/v1/documents/{uid}").json()["found"]
    rows = [
        {
            "index": f["index"],
            "take": f["checked"],
            "value": f["value"],
            "unit": f["unit"],
            "low": f["low"],
            "high": f["high"],
        }
        for f in found
    ]
    assert send("post", f"/{uid}/take", {"sampled_on": "", "rows": rows}).json()["saved"] is False  # the day is needed
    taken = send("post", f"/{uid}/take", {"sampled_on": "2026-11-03", "rows": rows}).json()
    assert taken["saved"] is True and "übernommen" in taken["said"][0]["text"]
    with subject_context(alice.subject_id):
        assert Observation.objects.filter(day=date(2026, 11, 3)).count() == sum(r["take"] for r in rows)
    assert send("post", f"/{uid}/read").json()["saved"] is True
    assert client.get(f"/api/v1/documents/{uid}").json()["status"] == "pending"
    # nobody else's
    make_user("bob@example.com")
    bob = signed_in("bob@example.com")
    assert bob.get(f"/api/v1/documents/{uid}").status_code == 404
    assert send("put", f"/{uid}", {"title": "x"}, who=bob).status_code == 404
    assert send("post", f"/{uid}/take", {"sampled_on": "2026-11-03", "rows": []}, who=bob).status_code == 404
    assert bob.delete(f"/api/v1/documents/{uid}").status_code == 404
    assert bob.get(reverse("documents:detail", args=[uid])).status_code == 404
    assert client.delete(f"/api/v1/documents/{uid}").json()["saved"] is True
    assert documents_of(alice) == []
