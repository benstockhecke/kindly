"""
Simple and detailed view, the health folder and "today" (ADR-0047). All
values synthetic.
"""

import pytest
from django.urls import reverse
from django.utils import timezone

from conftest import app_page, start_page
from test_sharing import signed_in

pytestmark = pytest.mark.django_db


@pytest.fixture
def alice(make_user):
    return make_user("alice@example.com")


@pytest.fixture
def client(alice):
    return signed_in("alice@example.com")


def _mode(user, mode):
    user.view_mode = mode
    user.save(update_fields=["view_mode"])


def test_new_accounts_start_simple():
    from accounts.models import User

    assert User(email="new@example.com").view_mode == "simple"


def test_the_simple_view_is_calm(client, alice):
    _mode(alice, "simple")
    client.post(
        reverse("planner:week"),
        {"action": "add", "title": "Synthetic walk", "day": timezone.localdate().isoformat(), "start": "17:00"},
    )
    page = start_page(client)
    assert 'class="mode-simple"' in page and reverse("themes") in page
    found = client.get("/api/v1/home/start").json()
    assert found["fixed"] is True and found["kinds"] == []  # no arranging, only the switch back
    values = client.get(reverse("health:index")).content.decode()
    assert f'href="{reverse("analysis:index")}"' in values  # the analyses in both views (ADR-0170)
    assert "Synthetic walk" in page  # today
    # the page starts with the person; "What's new" is a line below (DR-02)
    assert [w["type"] for w in found["widgets"]][:2] == ["today", "checkin"]


def test_the_detailed_view_shows_every_tool_and_the_switch(client, alice):
    _mode(alice, "full")
    page = start_page(client)
    assert "mode-simple" not in page and '"fixed": false' in page and '"kinds": [{' in page
    assert f'href="{reverse("analysis:index")}"' in client.get(reverse("health:entries")).content.decode()
    client.post(reverse("view_mode"), {"mode": "simple", "next": reverse("health:index")})
    alice.refresh_from_db()
    assert alice.view_mode == "simple"
    answer = client.post(reverse("view_mode"), {"mode": "full", "next": "https://evil.example/"})
    assert answer.url == "/"  # never to another site


def test_the_places_help_people_and_entry(client, alice):
    """ADR-0059: the former folder went into Help, History and People; Help
    into My topics and Plan (ADR-0067)."""
    assert client.get(reverse("folder")).url == reverse("themes")
    assert client.get(reverse("help")).url == reverse("themes")
    assert reverse("visit:emergency") in client.get(reverse("documents:index")).content.decode()  # records
    people = app_page(client, "people", "/api/v1/home/people")
    assert reverse("contacts:index") in people and reverse("sharing:index") in people
    entry = app_page(client, "entry", "/api/v1/home/entry")
    assert reverse("meds:index") in entry and reverse("documents:index") in entry
    assert "women:index" not in entry and "/women/" not in entry  # the module is off
