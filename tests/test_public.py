"""
Public pages per target group and the waiting list (Zielgruppen Z0.4, ADR-0122). Synthetic addresses only.
"""

import re

import pytest
from django.core import mail
from django.test import Client
from django.urls import reverse

pytestmark = pytest.mark.django_db(databases=["default", "data"])


def _pages():
    from core.modules import offered_packages
    from public.pages import PAGES

    return [k for k in PAGES if k in offered_packages()]


def test_every_target_group_has_its_page_and_recovery_none():
    client = Client()
    for key in _pages():
        assert client.get(reverse("public:topic", args=[key])).status_code == 200, key
    assert client.get(reverse("public:topic", args=["recovery"])).status_code == 404  # only with a counselling service
    assert client.get(reverse("public:topic", args=["nonsense"])).status_code == 404
    assert client.get(reverse("public:professionals")).status_code == 200


def test_no_cookie_no_script_nothing_from_other_servers_and_the_same_csp():
    client = Client()
    usual = client.get(reverse("account_login"))["Content-Security-Policy"]
    for url in [reverse("public:topic", args=[k]) for k in _pages()] + [reverse("public:professionals")]:
        response = client.get(url)
        page = response.content.decode()
        assert not response.cookies, url
        assert "<script" not in page, url
        loads = re.findall(r'<(?:img|link|iframe|source|video|audio|embed|object)\b[^>]*?(?:src|href)="([^"]+)"', page)
        assert loads and all(u.startswith("/") and not u.startswith("//") for u in loads), (url, loads)
        assert response["Content-Security-Policy"] == usual


def test_reach_is_only_a_sum():
    from core.models import UsageCount

    Client().get(reverse("public:topic", args=["sleep"]))
    Client().get(reverse("public:topic", args=["sleep"]))
    assert UsageCount.objects.get(metric="public", key="sleep").count == 2


def test_the_waiting_list_needs_the_confirmation_and_can_be_left():
    from public.models import WaitlistEntry

    client = Client()
    response = client.post(reverse("public:waitlist"), {"email": "Wait@Example.com", "topic": "menopause"})
    assert response.status_code == 200 and not response.cookies
    entry = WaitlistEntry.objects.get(email="wait@example.com")
    assert entry.topic == "menopause" and entry.confirmed_at is None
    assert len(mail.outbox) == 1 and reverse("public:waitlist_confirm", args=[entry.token]) in mail.outbox[0].body
    # the same answer again, and no second mail within the hour
    again = client.post(reverse("public:waitlist"), {"email": "wait@example.com", "topic": "menopause"})
    assert again.content == response.content and len(mail.outbox) == 1
    client.get(reverse("public:waitlist_confirm", args=[entry.token]))
    entry.refresh_from_db()
    assert entry.confirmed_at is not None
    client.post(reverse("public:waitlist_leave", args=[entry.token]))
    assert not WaitlistEntry.objects.filter(pk=entry.pk).exists()


def test_robots_and_wrong_addresses_land_nowhere():
    from public.models import WaitlistEntry

    client = Client()
    assert client.post(reverse("public:waitlist"), {"email": "nonsense"}).status_code == 400
    client.post(reverse("public:waitlist"), {"email": "robot@example.com", "website": "http://spam"})
    assert not WaitlistEntry.objects.exists() and not mail.outbox


def test_housekeeping_deletes_unconfirmed_entries_after_a_week():
    from datetime import timedelta

    from django.utils import timezone

    from accounts.management.commands.housekeeping import waitlist_cleanup
    from public.models import WaitlistEntry

    old = WaitlistEntry.objects.create(email="old@example.com")
    WaitlistEntry.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=8))
    WaitlistEntry.objects.create(email="new@example.com")
    assert waitlist_cleanup(timezone.now()) == 1
    assert list(WaitlistEntry.objects.values_list("email", flat=True)) == ["new@example.com"]


def test_the_waiting_list_can_be_switched_off(client, settings):
    """ADR-0193: a fresh public installation has nobody waiting; strangers must not make it send mails."""
    settings.KINDLY_WAITLIST = False
    assert client.post(reverse("public:waitlist"), {"email": "wait@example.com"}).status_code == 404
    assert reverse("public:waitlist") not in client.get(reverse("public:professionals")).content.decode()


def test_the_waiting_list_counts_the_visitor_not_caddy(client):
    for n in range(5):
        client.post(reverse("public:waitlist"), {"email": f"a{n}@example.com"}, HTTP_X_FORWARDED_FOR="203.0.113.9")
    refused = client.post(reverse("public:waitlist"), {"email": "b@example.com"}, HTTP_X_FORWARDED_FOR="203.0.113.9")
    other = client.post(reverse("public:waitlist"), {"email": "c@example.com"}, HTTP_X_FORWARDED_FOR="198.51.100.7")
    assert refused.status_code == 429 and other.status_code == 200
