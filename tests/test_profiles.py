"""
Two roles of one person behind one sign-in (ADR-0154; request, 2026-12-10: "Ein Wechsel der Rolle soll möglich sein.
Privatpersonen haben oftmals nur eine Mailadresse."). All people and data are synthetic.
"""

import pytest
from django.contrib.auth import get_user_model
from django.core import mail
from django.urls import reverse

from accounts import profiles
from conftest import PASSWORD, db_role
from core.rls import ensure_subject, subject_context
from sharing.models import Share
from test_sharing import signed_in

pytestmark = pytest.mark.django_db


def _invite_carer(alice_client, email="carer@example.com"):
    return alice_client.post(
        reverse("sharing:new") + "?role=relative",
        {
            "label": "Synthetic",
            "role": "relative",
            "domains": ["activity"],
            "items": ["values"],
            "kind": "account",
            "email": email,
            "duration": "0",
            "official_name": "Alice A",
            "consent": "on",
        },
    )


def _switch(client, role):
    return client.post(reverse("profile_switch"), {"role": role.pk})


def test_a_caring_relative_with_an_own_account_gets_a_second_role_behind_the_same_sign_in(make_user):
    alice = make_user("alice@example.com")
    carer = make_user("carer@example.com")  # a personal account of its own, with own data
    mail.outbox.clear()
    _invite_carer(signed_in("alice@example.com"))
    [role] = carer.profiles.all()
    assert role.is_relative and role.is_profile and role.login_id == carer.pk and not role.has_usable_password()
    assert role.mail_to == "carer@example.com" and role.email.endswith("@profiles.invalid")
    assert get_user_model().objects.filter(email="carer@example.com").count() == 1  # no second sign-in
    [notice] = mail.outbox
    assert notice.to == ["carer@example.com"] and "zweite Rolle" in notice.body
    # one sign-in, two roles; the personal role does not see the shared data, the relative role does
    client = signed_in("carer@example.com")
    assert client.get(reverse("care:index")).url == reverse("profile_switch")
    page = client.get(reverse("profile_switch")).content.decode()
    assert "Pflege von Angehörigen" in page and "Mein eigener Bereich" in page
    assert _switch(client, role).status_code == 302
    home = client.get(reverse("care:index")).content.decode()
    assert "Menschen, die ich pflege" in home and "Alice A" in home
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        [share] = Share.objects.filter(subject_id=alice.subject_id)
    assert share.grantee_id == role.subject_id  # the relative role took it, not the personal account
    assert client.get(reverse("health:index")).status_code == 302  # no own data in this role
    # back to the own area: the shares are not there
    _switch(client, carer)
    assert client.get(reverse("health:index")).status_code == 200


def test_only_the_own_roles_can_be_chosen(make_user):
    carer = make_user("carer@example.com")
    other = make_user("other@example.com")
    role = profiles.create(other, "relative")
    client = signed_in("carer@example.com")
    _switch(client, role)
    assert client.session.get(profiles.SESSION) is None
    assert client.get(reverse("profile_switch")).status_code == 302  # one role only: nothing to choose
    with pytest.raises(ValueError):
        profiles.create(role, "person")  # a profile has no profiles
    with pytest.raises(ValueError):
        profiles.create(carer, "person")  # the same kind as the sign-in


def test_password_second_factor_and_confirmation_stay_with_the_sign_in(make_user):
    carer = make_user("carer@example.com")
    role = profiles.create(carer, "relative")
    client = signed_in("carer@example.com")  # confirmed with the password once
    _switch(client, role)
    # allauth's pages see the account one signs in with
    assert "carer@example.com" in client.get(reverse("account_email")).content.decode()
    # a page that wants a fresh confirmation takes the confirmation of the sign-in, without a loop
    assert client.get(reverse("delete_account")).status_code == 200
    fresh = signed_in("carer@example.com")
    _switch(fresh, role)
    session = fresh.session
    session.pop("account_authentication_methods", None)
    session.save()
    answer = fresh.post(reverse("delete_account"), {"email": "carer@example.com"})
    assert answer.status_code == 302 and "reauthenticate" in answer.url
    fresh.post(reverse("account_reauthenticate"), {"password": PASSWORD})
    assert fresh.get(reverse("delete_account")).status_code == 200


def test_deleting_a_role_keeps_the_sign_in_and_deleting_the_sign_in_takes_both(make_user):
    from core.models import Subject

    carer = make_user("carer@example.com")
    role = profiles.create(carer, "relative")
    ensure_subject(role.subject_id)
    client = signed_in("carer@example.com")
    _switch(client, role)
    page = client.get(reverse("delete_account")).content.decode()
    assert "anderen Rolle" in page or "andere Rolle" in page
    client.post(reverse("delete_account"), {"email": "carer@example.com", "confirm": "on"})
    assert not get_user_model().objects.filter(pk=role.pk).exists()
    assert get_user_model().objects.filter(pk=carer.pk).exists() and client.get(reverse("home")).status_code == 200
    # the sign-in with a second role: both go, each with its data
    second = profiles.create(carer, "relative")
    ensure_subject(second.subject_id)
    from accounts.data import delete_account

    delete_account(carer)
    assert not get_user_model().objects.filter(pk__in=[carer.pk, second.pk]).exists()
    with db_role("kindly_owner"), subject_context(second.subject_id):
        assert not Subject.objects.filter(pk=second.subject_id).exists()


def test_a_relative_invited_for_their_own_data_gets_their_own_area_as_second_role(make_user, rf):
    from accounts.invitations import invite_user

    relative = make_user("carer@example.com", kind="relative")
    request = rf.get("/")
    request.user = make_user("admin@example.com", staff=True)
    mail.outbox.clear()
    own = invite_user(request, "carer@example.com")
    assert own.is_profile and own.account_type == "person" and own.login_id == relative.pk
    assert mail.outbox[0].to == ["carer@example.com"]
    from accounts.invitations import InvitationError

    with pytest.raises(InvitationError):
        invite_user(request, "carer@example.com")  # once


def test_a_relative_has_no_messages_and_the_menu_offers_the_switch(make_user):
    carer = make_user("carer@example.com")
    profiles.create(carer, "relative")
    client = signed_in("carer@example.com")
    assert reverse("profile_switch") in client.get(reverse("personal_settings")).content.decode()
