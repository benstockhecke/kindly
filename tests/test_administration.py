"""
kindly's own administration (ADR-0012, accounts/administration.py).
All accounts are synthetic.
"""

import pytest
from allauth.mfa.models import Authenticator
from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import Client
from django.urls import reverse

from accounts.models import SecurityPolicy
from conftest import PASSWORD, login

pytestmark = pytest.mark.django_db
User = get_user_model()


def reauthenticate(client):
    client.post(reverse("account_reauthenticate"), {"password": PASSWORD})


@pytest.fixture
def admin(client, make_user, totp_for):
    account = make_user("admin@example.com", staff=True)
    account.is_superuser = True
    account.save()
    code, _ = totp_for(account)
    login(client, "admin@example.com")
    client.post(reverse("mfa_authenticate"), {"code": code()})
    reauthenticate(client)
    client.account = account
    return client


@pytest.fixture
def alice(make_user):
    return make_user("alice@example.com")


def act(client, person, action, confirm=False):
    return client.post(
        reverse("administration:user_action", args=[person.pk, action]), {"confirm": "yes"} if confirm else {}
    )


def test_pages_in_kindly_style(admin, alice):
    for url in [
        reverse("administration:index"),
        reverse("administration:users"),
        reverse("administration:user", args=[alice.pk]),
        reverse("administration:security"),
        reverse("administration:invite"),
    ]:
        response = admin.get(url)
        assert response.status_code == 200, url
        page = response.content.decode()
        assert "site-header--admin" in page and "css/kindly.css" in page and "admin/css/base.css" not in page, url


def test_users_and_admin_only(client, alice, make_user):
    login(client, "alice@example.com")
    assert client.get(reverse("administration:index")).status_code == 403
    assert Client().get(reverse("administration:index")).status_code == 302  # anonymous: sign in first


def test_overview_counts(admin, alice, make_user):
    make_user("bob@example.com", password=None)  # invited, no password yet
    page = admin.get(reverse("administration:index")).content.decode()
    assert reverse("admin:index") in page  # technical administration for superusers
    counts = admin.get(reverse("administration:index")).context["counts"]
    assert counts["accounts"] == 2 and counts["admins"] == 1 and counts["invited"] == 1


def test_user_list_and_search(admin, alice, make_user):
    make_user("bob@example.com")
    users = admin.get(reverse("administration:users"), {"q": "ali"}).context["users"]
    assert [u.email for u in users] == ["alice@example.com"]


def test_invite(admin):
    response = admin.post(reverse("administration:invite"), {"email": "new@example.com"})
    person = User.objects.get(email="new@example.com")
    assert response.url == reverse("administration:user", args=[person.pk])
    assert not person.has_usable_password() and not person.is_staff
    assert len(mail.outbox) == 1
    assert LogEntry.objects.filter(object_id=str(person.pk)).exists()


def test_actions_need_a_fresh_login(client, make_user, totp_for, alice):
    account = make_user("admin@example.com", staff=True)
    account.is_superuser = True
    account.save()
    code, _ = totp_for(account)
    login(client, "admin@example.com")
    client.post(reverse("mfa_authenticate"), {"code": code()})
    response = act(client, alice, "lock")
    assert response.url.startswith(reverse("account_reauthenticate"))
    alice.refresh_from_db()
    assert alice.is_active


def test_lock_and_unlock_end_sessions(admin, alice):
    alice_client = Client()
    login(alice_client, "alice@example.com")
    alice_client.get(reverse("home"))
    act(admin, alice, "lock")
    alice.refresh_from_db()
    assert not alice.is_active
    assert alice_client.get(reverse("sources:index")).status_code == 302
    act(admin, alice, "unlock")
    alice.refresh_from_db()
    assert alice.is_active
    assert LogEntry.objects.filter(object_id=str(alice.pk)).count() == 2


def test_remove_second_factor_needs_confirmation(admin, alice, totp_for):
    totp_for(alice)
    act(admin, alice, "remove_second_factor")
    assert Authenticator.objects.filter(user=alice).exists()
    act(admin, alice, "remove_second_factor", confirm=True)
    assert not Authenticator.objects.filter(user=alice).exists()


def test_send_password_reset_link(admin, alice, make_user, totp_for):
    """ADR-0147: support sends the link; nobody in the administration sees or sets a password."""
    from accounts.models import SecurityEvent
    from test_blocks import admin as admin_client

    old_password = alice.password
    mail.outbox.clear()
    act(admin, alice, "send_password_reset")  # without confirming the identity: nothing
    assert not mail.outbox
    act(admin, alice, "send_password_reset", confirm=True)
    assert [m.to for m in mail.outbox] == [["alice@example.com"]] and "/accounts/password/reset/key/" in mail.outbox[
        0
    ].body
    alice.refresh_from_db()
    assert alice.password == old_password  # unchanged until the person chooses a new one
    assert SecurityEvent.objects.filter(user=alice, kind="password_reset_sent").exists()
    support = admin_client(make_user, totp_for, "support@example.com", superuser=False, roles=["Support"])
    mail.outbox.clear()
    act(support, alice, "send_password_reset", confirm=True)
    assert len(mail.outbox) == 1
    auditor = admin_client(make_user, totp_for, "audit@example.com", superuser=False, roles=["Prüfung"])
    assert act(auditor, alice, "send_password_reset", confirm=True).status_code == 403


def test_no_change_of_the_kind(admin, alice):
    """ADR-0142: a person's account never becomes an administration account."""
    assert act(admin, alice, "make_admin", confirm=True).status_code == 403
    alice.refresh_from_db()
    assert not alice.is_staff and alice.account_type == "person"


def test_delete_account(admin, alice):
    response = act(admin, alice, "delete", confirm=True)
    assert response.url == reverse("administration:users")
    assert not User.objects.filter(pk=alice.pk).exists()


def test_no_actions_on_own_account_except_signing_out_others(admin):
    me = admin.account
    for action in ["lock", "delete", "remove_second_factor"]:
        act(admin, me, action, confirm=True)
    me.refresh_from_db()
    assert me.is_active and me.is_superuser and Authenticator.objects.filter(user=me).exists()
    other = Client()
    login(other, "admin@example.com")  # second session (password step only)
    act(admin, me, "end_sessions")
    assert admin.get(reverse("administration:index")).status_code == 200  # own current session stays


def test_admin_without_full_rights_cannot_touch_full_admins(client, make_user, totp_for):
    from django.contrib.auth.models import Permission

    boss = make_user("boss@example.com", staff=True)
    boss.is_superuser = True
    boss.save()
    helper = make_user("helper@example.com", staff=True)
    helper.user_permissions.add(*Permission.objects.filter(codename__in=["view_user", "change_user"]))
    code, _ = totp_for(helper)
    login(client, "helper@example.com")
    client.post(reverse("mfa_authenticate"), {"code": code()})
    reauthenticate(client)
    assert act(client, boss, "lock").status_code == 403
    assert client.get(reverse("administration:security")).status_code == 403
    boss.refresh_from_db()
    assert boss.is_active


def test_security_settings(admin):
    response = admin.post(
        reverse("administration:security"),
        {
            "require_mfa_for_all": "on",
            "check_breached_passwords": "on",
            "session_idle_minutes": 20,
            "session_max_hours": 8,
        },
    )
    assert response.url == reverse("administration:security")
    policy = SecurityPolicy.objects.get()
    assert policy.require_mfa_for_all and policy.session_idle_minutes == 20
    assert LogEntry.objects.filter(content_type__model="securitypolicy").exists()
    response = admin.post(reverse("administration:security"), {"session_idle_minutes": 120, "session_max_hours": 8})
    assert response.status_code == 200 and SecurityPolicy.objects.get().session_idle_minutes == 20


def test_user_detail_shows_no_health_data(admin, alice):
    page = admin.get(reverse("administration:user", args=[alice.pk])).content.decode()
    assert "alice@example.com" in page and str(alice.subject_id) not in page


def test_schedule(admin):
    """ADR-0027: fetch intervals and the hour of the daily analyses."""
    from datetime import timedelta

    from sources import registry
    from sources.models import Schedule
    from sources.sync import sync_interval

    page = admin.get(reverse("administration:schedule")).content.decode()
    assert "Daten abrufen" in page or "Fetching data" in page
    source = next(a.source for a in __import__("accounts.administration", fromlist=["x"]).fetched_sources())
    # two small forms, shown in the table of the data sources (ADR-0152, AP4.7)
    response = admin.post(reverse("administration:schedule"), {"sync_minutes": 30, "analysis_hour": 4})
    assert response.url == reverse("administration:sources")
    response = admin.post(reverse("administration:schedule") + f"?source={source}", {"minutes": 240})
    assert response.url == reverse("administration:sources")
    assert "240 Min." in admin.get(reverse("administration:sources")).content.decode()
    row = Schedule.objects.get()
    assert (row.sync_minutes, row.analysis_hour, row.source_minutes) == (30, 4, {source: 240})
    assert sync_interval(source) == timedelta(minutes=240) and sync_interval("other") == timedelta(minutes=30)
    assert LogEntry.objects.filter(content_type__model="schedule").exists()
    response = admin.post(reverse("administration:schedule"), {"sync_minutes": 5, "analysis_hour": 4})
    assert response.status_code == 200 and Schedule.objects.get().sync_minutes == 30
    assert registry.all_adapters()
