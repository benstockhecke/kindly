"""The three kinds of account are fixed (ADR-0142): a person's, a professional's and an administration account
are chosen when the account is made and never change; roles exist only within a kind."""

from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import CommandError, call_command
from django.db import IntegrityError, transaction
from django.test import Client
from django.urls import reverse

from conftest import PASSWORD, login


def refused(change):
    with pytest.raises(IntegrityError), transaction.atomic():
        change()


@pytest.mark.parametrize(
    "kind,to",
    [
        ("person", "professional"),
        ("person", "admin"),
        ("professional", "person"),
        ("professional", "admin"),
        ("admin", "person"),
        ("admin", "professional"),
    ],
)
def test_the_database_refuses_every_change_of_the_kind(make_user, kind, to):
    account = make_user("someone@example.com", **({"staff": True} if kind == "admin" else {"kind": kind}))
    User = get_user_model()
    refused(lambda: User.objects.filter(pk=account.pk).update(account_type=to, is_staff=to == "admin"))
    refused(lambda: User.objects.filter(pk=account.pk).update(account_type=to))
    refused(lambda: User.objects.filter(pk=account.pk).update(is_staff=kind != "admin"))
    account.refresh_from_db()
    assert account.account_type == kind and account.is_staff == (kind == "admin")


def test_all_permissions_and_roles_only_for_administration_accounts(make_user):
    User = get_user_model()
    person, doc = make_user("alice@example.com"), make_user("doc@example.com", kind="professional")
    admin = make_user("admin@example.com", staff=True)
    refused(lambda: User.objects.filter(pk=person.pk).update(is_superuser=True))
    refused(lambda: User.objects.filter(pk=doc.pk).update(is_superuser=True))
    support = Group.objects.get(name="Support")
    refused(lambda: person.groups.add(support))
    refused(lambda: doc.groups.add(support))
    admin.groups.add(support)  # within the kind: roles
    User.objects.filter(pk=admin.pk).update(is_superuser=True)
    with pytest.raises(ValueError):
        User.objects.create_user("both@example.com", is_staff=True, account_type="professional")


def test_practices_only_for_professionals(make_user):
    from accounts.models import Practice, PracticeMember

    practice = Practice.objects.create(name="Synthetic Practice")
    for account in (make_user("alice@example.com"), make_user("admin@example.com", staff=True)):
        refused(lambda: PracticeMember.objects.create(practice=practice, user=account))
    PracticeMember.objects.create(practice=practice, user=make_user("doc@example.com", kind="professional"), admin=True)


def test_the_administration_offers_no_change_of_the_kind(make_user, totp_for):
    full = make_user("root@example.com", staff=True)
    full.is_superuser = True
    full.save()
    code, _ = totp_for(full)
    client = Client()
    login(client, "root@example.com")
    client.post(reverse("mfa_authenticate"), {"code": code()})
    client.post(reverse("account_reauthenticate"), {"password": PASSWORD})
    alice = make_user("alice@example.com")
    page = client.get(reverse("administration:user", args=[alice.pk])).content.decode()
    assert "make_admin" not in page and "make_user" not in page
    for action, person in (("make_admin", alice), ("make_user", full)):
        response = client.post(reverse("administration:user_action", args=[person.pk, action]), {"confirm": "yes"})
        assert response.status_code in (403, 404)
    alice.refresh_from_db()
    assert alice.account_type == "person" and not alice.is_staff


def test_the_server_command_does_not_turn_an_account_into_an_admin(make_user, settings):
    settings.ALLOWED_HOSTS = ["kindly.example"]
    make_user("alice@example.com")
    with pytest.raises(CommandError):
        call_command("invite_user", "alice@example.com", "--grant", "--superuser", stdout=StringIO())
    invited = get_user_model().objects.create_user("invited@example.com")
    with pytest.raises(CommandError):
        call_command("invite_user", "invited@example.com", "--resend", "--link", "--staff", stdout=StringIO())
    for email in ("alice@example.com", "invited@example.com"):
        account = get_user_model().objects.get(email=email)
        assert account.account_type == "person" and not account.is_staff and not account.is_superuser
    assert invited.pk


def test_an_invitation_makes_the_kind_once(rf, db):
    from accounts.invitations import InvitationError, invite_user

    request = rf.get("/", secure=True, HTTP_HOST="testserver")
    admin = invite_user(request, "new-admin@example.com", is_staff=True, send=False)
    doc = invite_user(request, "new-doc@example.com", account_type="professional", send=False)
    assert (admin.account_type, admin.is_staff, doc.account_type, doc.is_staff) == (
        "admin",
        True,
        "professional",
        False,
    )
    with pytest.raises(InvitationError):
        invite_user(request, "mixed@example.com", is_staff=True, account_type="professional", send=False)


# --- ADR-0143: administration accounts only through the administration ----------------------------------


def test_the_server_sets_up_only_the_first_admin(make_user, settings):
    settings.ALLOWED_HOSTS = ["kindly.example"]
    call_command("invite_user", "first@example.com", "--superuser", "--link", stdout=StringIO())  # nobody yet
    first = get_user_model().objects.get(email="first@example.com")
    assert first.account_type == "admin" and first.is_superuser
    first.set_password(PASSWORD)  # the first admin has set up the account: from now on only the administration
    first.save()
    for extra in (["--staff"], ["--superuser"]):
        with pytest.raises(CommandError, match="in the administration"):
            call_command("invite_user", "second@example.com", *extra, "--link", stdout=StringIO())
    assert not get_user_model().objects.filter(email="second@example.com").exists()
    with pytest.raises(CommandError, match="in the administration"):
        call_command("invite_user", "first@example.com", "--grant", "--superuser", stdout=StringIO())
    call_command("invite_user", "person@example.com", "--link", stdout=StringIO())  # a person: as before
    assert get_user_model().objects.get(email="person@example.com").account_type == "person"


def test_djangos_createsuperuser_is_switched_off(db):
    with pytest.raises(CommandError, match="administration"):  # where Django's createsuperuser ends
        get_user_model().objects.create_superuser("x@example.com", PASSWORD)
    assert not get_user_model().objects.filter(email="x@example.com").exists()
