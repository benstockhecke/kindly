import re

import pytest
from allauth.account.models import EmailAddress
from allauth.mfa.models import Authenticator
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.management import call_command
from django.urls import reverse

from conftest import PASSWORD, login

pytestmark = pytest.mark.django_db


def is_authenticated(client) -> bool:
    return "_auth_user_id" in client.session


# --- Registration and invitations -----------------------------------------


def test_self_signup_is_closed_by_default(client):
    response = client.post(
        "/accounts/signup/",
        {"email": "mallory@example.com", "password1": PASSWORD, "password2": PASSWORD},
    )
    assert "account/signup_closed.html" in [t.name for t in response.templates]
    assert not get_user_model().objects.filter(email="mallory@example.com").exists()


def test_self_signup_can_be_enabled(client, settings):
    settings.KINDLY_SIGNUP_OPEN = True
    client.post(
        "/accounts/signup/",
        {"email": "bob@example.com", "password1": PASSWORD, "password2": PASSWORD},
    )
    assert get_user_model().objects.filter(email="bob@example.com").exists()


def invitation_path(message) -> str:
    url = re.search(r"https?://\S+", message.body).group(0)
    return re.sub(r"^https?://[^/]+", "", url)


def test_invitation_lets_user_set_password_and_verifies_email(client):
    call_command("invite_user", "carol@example.com")

    user = get_user_model().objects.get(email="carol@example.com")
    assert not user.has_usable_password()
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == ["carol@example.com"]

    # allauth moves the key from the URL into the session and redirects.
    response = client.get(invitation_path(mail.outbox[0]), follow=True)
    set_password_url = response.redirect_chain[-1][0]
    response = client.post(set_password_url, {"password1": PASSWORD, "password2": PASSWORD})
    assert response.status_code == 302

    user.refresh_from_db()
    assert user.has_usable_password()
    assert EmailAddress.objects.get(user=user).verified

    login(client, "carol@example.com")
    assert is_authenticated(client)


def test_invitation_link_works_only_once(client):
    call_command("invite_user", "dave@example.com")
    path = invitation_path(mail.outbox[0])
    response = client.get(path, follow=True)
    client.post(response.redirect_chain[-1][0], {"password1": PASSWORD, "password2": PASSWORD})

    other = client.__class__()
    response = other.get(path, follow=True)
    assert response.context["token_fail"]


def test_invitation_for_existing_address_is_rejected(make_user):
    make_user("erin@example.com")
    with pytest.raises(Exception, match="already exists"):
        call_command("invite_user", "erin@example.com")


# --- Login ----------------------------------------------------------------


def test_login_with_verified_email(client, make_user):
    make_user()
    login(client, "alice@example.com")
    assert is_authenticated(client)


def test_login_requires_verified_email(client, make_user):
    make_user(verified=False)
    response = login(client, "alice@example.com")
    assert not is_authenticated(client)
    assert response.url == reverse("account_email_verification_sent")


def test_wrong_password_is_rejected(client, make_user):
    make_user()
    login(client, "alice@example.com", password="wrong password entirely")
    assert not is_authenticated(client)


def test_short_passwords_are_rejected(client, settings):
    settings.KINDLY_SIGNUP_OPEN = True
    response = client.post(
        "/accounts/signup/",
        {"email": "frank@example.com", "password1": "short pw 1", "password2": "short pw 1"},
    )
    assert response.status_code == 200
    assert not get_user_model().objects.filter(email="frank@example.com").exists()


def test_password_reset_sends_mail(client, make_user):
    make_user()
    client.post("/accounts/password/reset/", {"email": "alice@example.com"})
    assert len(mail.outbox) == 1


def test_password_reset_does_not_reveal_unknown_addresses(client):
    response = client.post("/accounts/password/reset/", {"email": "nobody@example.com"})
    assert response.status_code == 302  # same response as for a known address


# --- MFA ------------------------------------------------------------------


def test_user_with_totp_must_enter_code(client, make_user, totp_for):
    user = make_user()
    current_code, _ = totp_for(user)

    response = login(client, "alice@example.com")
    assert response.url == reverse("mfa_authenticate")
    assert not is_authenticated(client)
    # recognisable for password managers of all kinds
    page = client.get(reverse("mfa_authenticate")).content.decode()
    field = page.split('name="code"')[0].rsplit("<input", 1)[1] + page.split('name="code"')[1].split(">", 1)[0]
    assert 'autocomplete="one-time-code"' in field and 'id="id_totp_code"' in field and "Authenticator" in field
    assert "Einmalcode (TOTP)" in page

    client.post(reverse("mfa_authenticate"), {"code": current_code()})
    assert is_authenticated(client)


def test_wrong_totp_code_is_rejected(client, make_user, totp_for):
    user = make_user()
    totp_for(user)
    login(client, "alice@example.com")
    client.post(reverse("mfa_authenticate"), {"code": "000000"})
    assert not is_authenticated(client)


def test_totp_secret_is_encrypted_in_database(make_user, totp_for):
    user = make_user()
    _, secret = totp_for(user)
    stored = Authenticator.objects.get(user=user, type=Authenticator.Type.TOTP).data["secret"]
    assert secret not in stored


def test_staff_without_mfa_is_confined_to_mfa_setup(client, make_user):
    make_user(staff=True)
    login(client, "alice@example.com")
    assert is_authenticated(client)

    for path in ["/", "/admin/", reverse("personal_settings"), reverse("usersessions_list")]:
        response = client.get(path)
        assert response.status_code == 302, path
        assert response.url == reverse("mfa_index"), path

    assert client.get(reverse("mfa_index")).status_code == 200
    assert client.get(reverse("mfa_activate_totp")).status_code in (200, 302)


def test_staff_with_mfa_reaches_the_administration_but_not_djangos_admin(client, make_user, totp_for):
    user = make_user(staff=True)
    current_code, _ = totp_for(user)
    login(client, "alice@example.com")
    client.post(reverse("mfa_authenticate"), {"code": current_code()})
    assert client.get(reverse("administration:index")).status_code == 200
    assert client.get("/admin/").status_code == 403  # only with all permissions (ADR-0141)


def test_recovery_codes_alone_do_not_satisfy_staff_mfa(client, make_user):
    from allauth.mfa.recovery_codes.internal.auth import RecoveryCodes

    user = make_user(staff=True)
    RecoveryCodes.activate(user)
    client.force_login(user)
    assert client.get("/").url == reverse("mfa_index")


def test_admin_login_goes_through_allauth(client):
    response = client.get("/admin/login/")
    assert response.status_code == 302
    assert response.url.startswith(reverse("account_login"))


def test_non_staff_without_mfa_is_not_redirected(client, make_user):
    client.force_login(make_user())
    assert client.get("/").status_code == 200


# --- Sessions and settings ------------------------------------------------


def test_sessions_page_lists_current_session(client, make_user):
    make_user()
    login(client, "alice@example.com")
    client.post(reverse("account_reauthenticate"), {"password": PASSWORD})  # ASVS 7.5.2
    response = client.get(reverse("usersessions_list"))
    assert response.status_code == 200
    assert len(response.context["sessions"]) == 1


def test_language_is_saved_in_personal_settings(client, make_user):
    user = make_user()
    client.force_login(user)
    client.post(reverse("personal_settings"), {"language": "de"})
    user.refresh_from_db()
    assert user.language == "de"


def test_pages_require_login(client):
    for path in ["/", reverse("personal_settings")]:
        response = client.get(path)
        assert response.status_code == 302
        assert response.url.startswith(reverse("account_login"))


# --- Admin invitation page --------------------------------------------------


def test_inviting_is_in_kindlys_administration_not_in_djangos(client, make_user, totp_for):
    """Django's admin had an invitation page of its own, without fresh sign-in (ADR-0141): it is gone, its
    user list links to kindly's invitation."""
    from django.urls import NoReverseMatch

    admin = make_user("root@example.com", staff=True)
    admin.is_superuser = True
    admin.save()
    current_code, _ = totp_for(admin)
    login(client, "root@example.com")
    client.post(reverse("mfa_authenticate"), {"code": current_code()})
    with pytest.raises(NoReverseMatch):
        reverse("admin:accounts_user_invite")
    page = client.get(reverse("admin:accounts_user_changelist")).content.decode()
    assert reverse("administration:invite") in page


def test_users_choose_mfa_themselves_and_passkeys_are_off_for_now(client, make_user):
    client.force_login(make_user())
    page = client.get(reverse("mfa_index")).content.decode()
    assert reverse("mfa_activate_totp") in page
    from django.conf import settings

    assert "webauthn" not in settings.MFA_SUPPORTED_TYPES
    assert not settings.MFA_PASSKEY_LOGIN_ENABLED
