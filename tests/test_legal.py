"""
Privacy notice, imprint and the consent to processing health data
(ADR-0103, test of 2026-12-07: R-01, R-13, R-25). Synthetic accounts only.
"""

import pytest
from django.test import Client, override_settings
from django.urls import reverse

from accounts.legal import CONSENT_VERSION
from conftest import login

pytestmark = pytest.mark.django_db


def test_privacy_notice_and_imprint_are_public_and_linked_everywhere(make_user):
    anonymous = Client()
    for name in ("privacy", "imprint"):
        assert anonymous.get(reverse(name)).status_code == 200
    login_page = anonymous.get(reverse("account_login")).content.decode()
    assert reverse("privacy") in login_page and reverse("imprint") in login_page
    make_user("tom@example.com")
    c = Client()
    login(c, "tom@example.com")
    for name in ("home", "personal_settings", "sources:index", "consent"):
        page = c.get(reverse(name), follow=True).content.decode()
        assert reverse("privacy") in page and reverse("imprint") in page, name


def test_missing_operator_details_are_marked_not_left_empty():
    page = Client().get(reverse("imprint")).content.decode()
    assert "legal-gap" in page
    with override_settings(
        KINDLY_OPERATOR={
            "name": "Synthetic Operator",
            "address": "Teststraße 1\n12345 Teststadt",
            "email": "operator@example.com",
            "phone": "",
            "hosting": "Synthetic server at Synthetic Hosting Ltd.",
        }
    ):
        page = Client().get(reverse("privacy")).content.decode()
    assert "Synthetic Operator" in page and "legal-gap" not in page
    assert "Synthetic Hosting Ltd." in page


def test_the_texts_claim_nothing_about_an_operator_they_do_not_know(settings):
    """ADR-0193: the privacy notice named one operator's providers and a test phase; in somebody else's
    installation that would be false."""
    settings.KINDLY_OPERATOR = {"name": "", "address": "", "email": "", "phone": "", "hosting": ""}
    settings.KINDLY_BETA = False
    privacy = Client().get(reverse("privacy")).content.decode()
    imprint = Client().get(reverse("imprint")).content.decode()
    assert "wo es läuft und welche Anbieter" in privacy
    for page in (privacy, imprint):
        assert "Testphase" not in page and "auf Einladung" not in page
    settings.KINDLY_BETA = True
    assert "Testphase" in Client().get(reverse("privacy")).content.decode()


def test_without_consent_a_person_reaches_only_the_consent_step_and_stores_nothing(make_user):
    from health.models import Observation

    make_user("new@example.com", consent=False)
    c = Client()
    login(c, "new@example.com")
    response = c.get(reverse("health:own"))
    assert response.status_code == 302 and response.url.startswith(reverse("consent"))
    response = c.post(reverse("health:own"), {"kind": "body", "loinc:29463-7": "80"})
    assert response.status_code == 302 and response.url == reverse("consent")
    assert not Observation.objects.exists()
    page = c.get(reverse("consent")).content.decode()
    assert 'class="tabbar"' not in page and "data-assistant" not in page  # no menu leading back here
    for name in ("privacy", "imprint", "export_data", "delete_account"):  # taking everything back stays possible
        response = c.get(reverse(name))
        assert not (response.status_code == 302 and response.url.startswith(reverse("consent"))), name


def test_consent_needs_both_boxes_and_is_kept_with_its_version(make_user):
    user = make_user("new@example.com", consent=False)
    c = Client()
    login(c, "new@example.com")
    c.post(reverse("consent"), {"health": "on"})  # the minimum age is missing
    user.refresh_from_db()
    assert user.health_consent_version == ""
    response = c.post(reverse("consent") + "?next=/values/", {"health": "on", "age": "on"})
    assert response.status_code == 302 and response.url == "/values/"
    user.refresh_from_db()
    assert user.health_consent_version == CONSENT_VERSION and user.health_consent_at is not None
    assert c.get(reverse("home")).status_code == 200
    # an outside address after consenting is not followed
    user.health_consent_version = ""
    user.save()
    response = c.post(reverse("consent") + "?next=https://evil.example/", {"health": "on", "age": "on"})
    assert response.url == reverse("home")


def test_a_new_version_asks_again(make_user):
    user = make_user("old@example.com", consent=False)
    user.health_consent_version = "2000-01-01"
    user.save()
    c = Client()
    login(c, "old@example.com")
    assert c.get(reverse("home")).url.startswith(reverse("consent"))
    assert (
        "has changed" in c.get(reverse("consent")).content.decode()
        or "hat sich geändert" in c.get(reverse("consent")).content.decode()
    )


def test_professional_and_administration_accounts_are_not_asked(make_user):
    from accounts.legal import needs_consent

    pro = make_user("doc@example.com", consent=False, kind="professional")
    admin = make_user("admin@example.com", consent=False, staff=True)
    assert not needs_consent(pro) and not needs_consent(admin)
    assert needs_consent(make_user("person@example.com", consent=False))
