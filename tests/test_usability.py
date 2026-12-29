"""
Changes from the usability review of 2026-12-06: topics for a module switched
on alone, help in a crisis always under "More", messages announced, the
diary review address, the guided start without distractions, du everywhere.
"""

import pytest
from django.urls import reverse

from test_sharing import signed_in

pytestmark = pytest.mark.django_db


def test_a_module_switched_on_alone_shows_its_topic(make_user):
    make_user("tom@example.com", modules=["training"])
    client = signed_in("tom@example.com")
    page = client.get(reverse("themes"), follow=True).content.decode()
    assert reverse("theme_fitness") in page or "Training" in page
    assert client.get("/api/v1/home/topics").json()["tiles"]  # not the empty page ("nothing here yet")


def test_more_always_holds_the_settings_and_help_in_a_crisis(make_user, settings):
    """ADR-0167: the data sources are set up in the settings; "More" leads there."""
    settings.KINDLY_CRISIS_HINTS = True  # the crisis hints, when switched on
    make_user("tom@example.com", modules=["training"])
    client = signed_in("tom@example.com")
    page = client.get(reverse("home")).content.decode()
    more = page.split("tabbar-more-body")[1].split("</details>")[0]
    assert reverse("personal_settings") in more and 'href="tel:08001110111"' in more and 'href="tel:112"' in more
    settings_page = client.get(reverse("personal_settings")).content.decode()
    assert reverse("sources:index") in settings_page.split('class="settings-nav"')[1].split("</nav>")[0]


def test_messages_are_announced_and_passwords_can_be_shown(make_user):
    make_user("tom@example.com")
    client = signed_in("tom@example.com")
    page = client.get(reverse("assistant:settings")).content.decode()
    assert "js/password.js" in page and 'data-show-password="Passwort anzeigen"' in page
    client.post(reverse("assistant:settings"), {"action": "key", "provider": "anthropic", "api_key": "x"})
    page = client.post(reverse("assistant:settings"), {"action": "chat_clear"}, follow=True).content.decode()
    assert 'class="messages" role="status"' in page


def test_the_diary_review_address_leads_to_the_diary(make_user):
    make_user("tom@example.com")
    response = signed_in("tom@example.com").get(reverse("mind:review"))
    assert response.status_code == 302 and response.url == reverse("mind:diary")


def test_the_guided_start_has_no_tab_bar_and_no_chat(make_user):
    user = make_user("new@example.com")
    user.welcomed = False
    user.save(update_fields=["welcomed"])
    page = signed_in("new@example.com").get(reverse("welcome")).content.decode()
    assert 'class="tabbar"' not in page and "data-assistant" not in page


def test_allauth_speaks_with_du():
    from django.utils import translation

    with translation.override("de"):
        assert translation.gettext("Please reauthenticate to safeguard your account.").startswith(
            "Zum Schutz deines Kontos"
        )
        assert "Sie " not in translation.gettext("Are you sure?")
