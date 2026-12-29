"""
Report for an appointment and emergency card (ADR-0052). All values
synthetic.
"""

import pytest
from django.urls import reverse

from conftest import app_page, report_page
from core.rls import subject_context
from test_sharing import signed_in

pytestmark = pytest.mark.django_db


@pytest.fixture
def alice(make_user):
    user = make_user("alice@example.com")
    user.official_name, user.birth_year = "Alice Example", 1980
    user.save()
    return user


@pytest.fixture
def client(alice):
    return signed_in("alice@example.com")


def test_the_report_with_questions_values_and_medications(client, alice):
    from django.utils import timezone

    client.post(
        reverse("meds:index"),
        {"action": "add", "name": "Synthetamol", "dose": "1", "form": "tablet", "time": ["08:00"]},
    )
    client.post(
        reverse("health:own"),
        {"area": "vitals", "loinc:8480-6": "128", "loinc:8462-4": "82", "day": timezone.localdate().isoformat()},
    )
    client.post(reverse("visit:report"), {"questions": "Synthetic question about sleep", "days": "30"})
    page = report_page(client)
    assert "Alice Example" in page and "Synthetic question about sleep" in page and "Synthetamol" in page
    with subject_context(alice.subject_id):
        from visit.models import VisitNote

        assert "Synthetic" not in str(VisitNote.objects.get().box)
    assert reverse("visit:report") in client.get(reverse("documents:index")).content.decode()  # records


def test_the_cpap_report(alice):
    from datetime import date

    from visit import report

    class Fake:
        pass

    # usage minutes per night: 5 nights, 3 of them at least 4 hours
    import visit.report as R

    days = {date(2026, 11, d): m for d, m in ((1, 300), (2, 250), (3, 100), (4, 0), (5, 400))}
    original = R._daily
    R._daily = lambda subject_id, codes, start, end: {
        R.CPAP_USAGE: days,
        R.CPAP_AHI: {date(2026, 11, 1): 3.0, date(2026, 11, 2): 5.0},
    }
    try:
        result = report.cpap(alice.subject_id, date(2026, 11, 1), date(2026, 11, 5))
    finally:
        R._daily = original
    assert result["nights"] == 5 and result["used"] == 4 and result["compliant"] == 3 and result["percent"] == 60
    assert result["ahi"] == 4.0


def test_the_emergency_card(client, alice):
    client.post(
        reverse("contacts:index"), {"action": "add", "name": "Synthetic Partner", "phone": "0170 1", "role": "private"}
    )
    from contacts.models import Contact

    with subject_context(alice.subject_id):
        contact = Contact.objects.get()
    client.post(
        reverse("visit:emergency"),
        {"blood_group": "A+", "allergies": "Synthetic penicillin", "contact": [str(contact.pk)]},
    )
    page = app_page(client, "visit:emergency", "/api/v1/visit/emergency")
    assert '"blood_group": "A+"' in page and "Synthetic penicillin" in page
    assert '"name": "Synthetic Partner", "phone": "0170 1", "chosen": true' in page
    from visit.models import EmergencyCard

    with subject_context(alice.subject_id):
        assert "Synthetic" not in str(EmergencyCard.objects.get().box)


def test_report_and_card_over_the_api(client, alice, make_user):
    def send(method, path, body=None, who=client):
        return getattr(who, method)(f"/api/v1/visit{path}", body or {}, content_type="application/json")

    report = client.get("/api/v1/visit/report").json()
    assert report["kind"]["key"] == "general" and report["days"] in report["periods"] and report["questions"] == ""
    assert '<article class="report">' in report["document"] and "<form" not in report["document"]  # a document
    assert client.get("/api/v1/visit/report", {"kind": "nothing", "days": "7"}).json()["kind"]["key"] == "general"
    assert client.get("/api/v1/visit/report", {"days": "90"}).json()["days"] == 90
    typed = "Synthetic <b>question</b>?"
    assert send("put", "/report/questions", {"questions": typed}).json()["saved"] is True
    report = client.get("/api/v1/visit/report").json()
    assert report["questions"] == typed
    assert "Synthetic &lt;b&gt;question&lt;/b&gt;?" in report["document"]  # what a person typed is escaped
    assert send("post", "/report/questions/nothing").status_code == 404
    # the emergency card: only the person's own contacts, five at most, a known blood group
    client.post(reverse("contacts:index"), {"action": "add", "name": "Synthetic Partner", "phone": "0170 1"})
    card = client.get("/api/v1/visit/emergency").json()
    assert card["has_card"] is False and [c["chosen"] for c in card["contacts"]] == [False]
    mine = card["contacts"][0]["id"]
    body = {"blood_group": "Z9", "allergies": "Synthetic penicillin", "contacts": [mine, 999999]}
    assert send("put", "/emergency", body).json()["saved"] is True
    card = client.get("/api/v1/visit/emergency").json()
    assert card["has_card"] and card["blood_group"] == "" and card["allergies"] == "Synthetic penicillin"
    assert [c["chosen"] for c in card["contacts"]] == [True] and "Alice" in card["who"] and "kindly" in card["source"]
    make_user("bob@example.com")
    other = signed_in("bob@example.com").get("/api/v1/visit/emergency").json()
    assert other["has_card"] is False and other["contacts"] == [] and other["allergies"] == ""
