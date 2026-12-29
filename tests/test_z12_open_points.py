"""
Zielgruppen Z12 (CPAP and professionals): the open points UXP-05 (CPAP upload on a tablet) and FA-10 (a new
professional account by invitation). FA-09 and lab ranges in the report were done before. Synthetic data only.
"""

import pytest
from django.test import Client
from django.urls import reverse

from conftest import login

pytestmark = pytest.mark.django_db(databases=["default", "data"])


def test_the_cpap_upload_is_steps_with_the_ipad_way_and_a_folded_time_zone(make_user, settings):
    make_user("helga@example.com")
    client = Client()
    login(client, "helga@example.com")
    from test_sources_ui import reauthenticate

    reauthenticate(client)
    page = client.get(reverse("sources:upload", args=["resmed"])).content.decode()
    assert '<ol class="steps">' in page and "„Dateien“" in page and "Komprimieren" in page
    assert "<details" in page and "Zeitzone des Geräts: Europe/Berlin" in page


def test_an_invitation_reads_as_creating_the_account_and_ends_with_sign_in(rf):
    from django.template.loader import render_to_string

    from accounts.models import User

    user = User(email="dr.neu@example.com")
    user.set_unusable_password()

    class Form:
        pass

    form = Form()
    form.user = user
    request = rf.get("/")
    from django.contrib.auth.models import AnonymousUser

    request.user = AnonymousUser()
    from django.utils import translation

    with translation.override("de"):
        page = render_to_string(
            "account/password_reset_from_key.html", {"form": form, "action_url": "/x/"}, request=request
        )
        done = render_to_string("account/password_reset_from_key_done.html", {}, request=request)
    assert "Konto anlegen" in page and "Passwort ändern" not in page and "„Passwort“" in page
    assert reverse("account_login") in done and "Jetzt anmelden" in done


def test_the_waiting_page_names_the_duration_and_hides_the_professional_menu(make_user):
    doc = make_user("neu@example.com", kind="professional")
    doc.review = "pending"
    doc.save()
    client = Client()
    login(client, "neu@example.com")
    page = client.get(reverse("care:waiting")).content.decode()
    assert "Werktage" in page and "eigene Angabe" in page
    assert reverse("care:packages") not in page
