"""
The interactive introductions (modules/tour.py, ADR-0193): once on the start page of a new personal account and
on the overview of a new administration account, for professional and relatives' accounts too; again on request,
never by itself for accounts that existed before. The last step says where to find it again.
"""

import json
import re
from pathlib import Path

import pytest
from django.test import Client
from django.urls import reverse

from conftest import login

pytestmark = pytest.mark.django_db(databases=["default", "data"])
SRC = Path(__file__).resolve().parents[1] / "src"
AGAIN = "So findest du die Einführung wieder"


def _tour(html: str) -> dict | None:
    found = re.search(r'<script id="tour-steps" type="application/json">(.*?)</script>', html, re.S)
    return json.loads(found.group(1)) if found else None


def _new(make_user, email="new@example.com"):
    user = make_user(email)
    user.toured = False
    user.save(update_fields=["toured"])
    client = Client()
    login(client, email)
    return user, client


def test_a_new_person_gets_the_tour_on_the_start_page_once(make_user):
    user, client = _new(make_user)
    html = client.get(reverse("home")).content.decode()
    tour = _tour(html)
    assert tour is not None and "js/tour.js" in html and "css/tour.css" in html
    titles = [s["title"] for s in tour["steps"]]
    assert titles[0].startswith("Willkommen bei") and titles[-1] == AGAIN
    assert {"Heute", "Eintragen", "Seite anpassen", "Konto und Einstellungen"} <= set(titles)
    # the first and the last step stand in the middle; the others point at something
    assert "targets" not in tour["steps"][0]
    assert all(s.get("targets") for s in tour["steps"][1:])
    # the last step says where the tour is found again, and points there (request, 2026-12-22
    last = tour["steps"][-1]
    assert "jederzeit erneut aufrufen" in last["text"] and "„Einführung zeigen“" in last["text"]
    assert last["targets"] == [".profile-menu > summary"] and "Einführung zeigen" in html
    # addressed as the person chose (de: du)
    assert "bestimmst du" in tour["steps"][1]["text"]
    assert _tour(client.get(reverse("health:index")).content.decode()) is None  # only on the start page

    assert client.post(reverse("tour_done")).status_code == 204
    user.refresh_from_db()
    assert user.toured
    assert _tour(client.get(reverse("home")).content.decode()) is None
    # again on request: the link in the menu at the name
    again = client.get(reverse("home") + "?tour=1").content.decode()
    assert _tour(again) is not None and f'href="{reverse("home")}?tour=1"' in again


def test_the_steps_point_at_the_menu_as_it_is_drawn(make_user):
    _user, client = _new(make_user)
    html = client.get(reverse("home")).content.decode()
    tour = _tour(html)
    by_title = {s["title"]: s for s in tour["steps"]}
    for title, name in (("Heute", "home"), ("Eintragen", "entry")):
        url = reverse(name)
        assert any(f'href="{url}"' in t for t in by_title[title]["targets"])
        assert f'href="{url}"' in html  # the link the step points at is on the page
    assert (
        'class="profile-menu"' in html and ".profile-menu > summary" in by_title["Konto und Einstellungen"]["targets"]
    )


def test_marking_it_seen_needs_a_signed_in_post(make_user):
    assert Client().post(reverse("tour_done")).status_code == 302  # to the sign-in
    _user, client = _new(make_user)
    assert client.get(reverse("tour_done")).status_code == 405


def _accompanying(make_user, email, kind, review="approved"):
    user = make_user(email, kind=kind)
    user.toured, user.review = False, review
    if kind == "professional":
        user.profession, user.first_name = "doctor", "Dr. Synthetic"
    user.save()
    client = Client()
    login(client, email)
    return client


def test_a_professional_account_gets_its_own_tour(make_user):
    """request, 2026-12-22: "Für andere Personen wie fachrollen brauchen wir auch tutorials." """
    client = _accompanying(make_user, "pro@example.com", "professional")
    html = client.get(reverse("home"), follow=True).content.decode()
    tour = _tour(html)
    assert tour is not None
    titles = [s["title"] for s in tour["steps"]]
    assert titles == ["Willkommen bei kindly", "Übersicht", "Personen", "Nachrichten", "Konto und Einstellungen", AGAIN]
    assert "Einträge" not in " ".join(titles) and "begleiten" in tour["steps"][0]["text"]
    # what the steps point at is on the page, and so is the link to see the tour again
    assert f'href="{reverse("care:messages")}"' in html and f'href="{reverse("care:index")}"' in html
    assert any(f'href="{reverse("care:messages")}"' in t for t in tour["steps"][3]["targets"])
    assert f'href="{reverse("home")}?tour=1"' in html and 'class="main-nav"' in html
    assert client.post(reverse("tour_done")).status_code == 204
    assert _tour(client.get(reverse("home"), follow=True).content.decode()) is None
    assert _tour(client.get(reverse("home") + "?tour=1", follow=True).content.decode()) is not None


def test_a_professional_account_under_review_waits_for_its_menu(make_user):
    client = _accompanying(make_user, "wait@example.com", "professional", review="pending")
    assert _tour(client.get(reverse("home"), follow=True).content.decode()) is None


def test_a_relatives_account_gets_its_own_tour(make_user):
    client = _accompanying(make_user, "rel@example.com", "relative")
    tour = _tour(client.get(reverse("home"), follow=True).content.decode())
    assert tour is not None
    titles = [s["title"] for s in tour["steps"]]
    assert titles == [
        "Willkommen bei kindly",
        "Übersicht",
        "Menschen, die ich pflege",
        "Konto und Einstellungen",
        AGAIN,
    ]
    assert "nahesteht" in tour["steps"][0]["text"]


def test_a_new_administration_account_gets_its_own_tour(make_user, totp_for):
    from test_blocks import admin

    client = admin(make_user, totp_for)
    client.account.toured = False
    client.account.save(update_fields=["toured"])
    html = client.get(reverse("administration:index")).content.decode()
    tour = _tour(html)
    assert tour is not None
    titles = [s["title"] for s in tour["steps"]]
    assert titles[0] == "Willkommen in der Verwaltung"
    assert {"Einladungen", "Medizinische Funktionen", "System", "Mails"} <= set(titles)
    assert titles[-1] == AGAIN and tour["steps"][-1]["targets"] == [".admin-account > summary"]
    assert 'class="profile-menu admin-account"' in html
    assert f'href="{reverse("administration:index")}?tour=1"' in html
    # every step in between points at an entry of the menu that is on the page
    for step in tour["steps"][1:-1]:
        href = re.search(r'href="([^"]+)"', step["targets"][0]).group(1)
        assert f'href="{href}"' in html, step["title"]
    assert _tour(client.get(reverse("administration:system")).content.decode()) is None
    client.post(reverse("tour_done"))
    assert _tour(client.get(reverse("administration:index")).content.decode()) is None
    assert _tour(client.get(reverse("administration:index") + "?tour=1").content.decode()) is not None


def test_an_admin_with_few_rights_is_shown_only_what_the_menu_has(make_user, totp_for):
    from test_blocks import admin

    client = admin(make_user, totp_for, "support@example.com", superuser=False, roles=["Support"])
    client.account.toured = False
    client.account.save(update_fields=["toured"])
    html = client.get(reverse("administration:index")).content.decode()
    for step in _tour(html)["steps"][1:-1]:
        href = re.search(r'href="([^"]+)"', step["targets"][0]).group(1)
        assert f'href="{href}"' in html, step["title"]


def test_accounts_that_existed_before_are_not_shown_it():
    migration = (SRC / "accounts/migrations/0040_toured.py").read_text()
    assert "update(toured=True)" in migration


def test_the_script_sends_nothing_but_seen_and_changes_no_page():
    script = (SRC / "static/js/tour.js").read_text()
    assert script.count("fetch(") == 1 and "root.dataset.done" in script
    assert "innerHTML" not in script  # texts go in as text, never as markup
    assert "localStorage" not in script and "sessionStorage" not in script
    for key in ("Escape", "ArrowRight", "ArrowLeft", "Tab"):
        assert f'"{key}"' in script
    assert 'setAttribute("aria-modal", "true")' in script
    # ending it early leads to the last step first: nobody leaves without knowing where it is (request, 2026-12-22
    assert 'button(labels.skip, "button-secondary button-small tour-skip", leave)' in script


def test_without_the_beta_nothing_of_it_is_shown(make_user, totp_for, settings):
    """A public installation is no beta (ADR-0193; request, 2026-12-22: "beta und Fehler melden entfernen"): no mark at
    the name, no "Report a bug", no entry for reports in the administration."""
    from test_blocks import admin

    make_user("plain@example.com")
    person = Client()
    login(person, "plain@example.com")
    root = admin(make_user, totp_for)
    reports = f'href="{reverse("administration:feedback")}"'
    page = person.get(reverse("home")).content.decode()
    assert "beta-badge" in page and "data-feedback-open" in page
    assert reports in root.get(reverse("administration:index")).content.decode()

    settings.KINDLY_BETA = False
    page = person.get(reverse("home")).content.decode()
    assert "beta-badge" not in page and "data-feedback-open" not in page and "js/feedback.js" not in page
    assert reports not in root.get(reverse("administration:index")).content.decode()
