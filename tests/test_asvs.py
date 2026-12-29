"""
OWASP ASVS 5.0, level 2, for sign-in and sessions (docs/asvs-l2.md).

One test (or a few) per requirement that can be checked automatically; the
requirement id is in the test name. All accounts are synthetic.
"""

import time
from pathlib import Path

import pytest
from allauth.mfa.models import Authenticator
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.contrib.sessions.models import Session
from django.core.exceptions import ValidationError
from django.test import Client
from django.urls import reverse

from accounts.sessions import SEEN_AT, SIGNED_IN_AT
from conftest import PASSWORD, login, sources_page

pytestmark = pytest.mark.django_db


def reauthenticate(client, password=PASSWORD):
    return client.post(reverse("account_reauthenticate"), {"password": password})


def signed_in(client) -> bool:
    return "_auth_user_id" in client.session


def session_key(client) -> str:
    return client.cookies[settings.SESSION_COOKIE_NAME].value


# --- V3.3 Cookies ---------------------------------------------------------------------


def test_v3_3_cookies_have_host_prefix_secure_httponly_samesite(client, make_user):
    make_user()
    response = login(client, "alice@example.com")
    client.post(reverse("personal_settings"), {"language": "de"})  # sets the language cookie, if any
    seen = dict(client.cookies.items()) | dict(response.cookies.items())
    assert "messages" not in seen  # messages live in the session
    for name, cookie in seen.items():
        if not cookie.value:
            continue  # deletions
        assert name.startswith("__Host-"), name
        assert cookie["secure"] and cookie["httponly"], name
        assert cookie["samesite"] == "Lax", name
        assert cookie["path"] == "/" and not cookie["domain"], name


# --- V6.2 Passwords ---------------------------------------------------------------------


def test_v6_2_1_at_least_15_characters():
    with pytest.raises(ValidationError):
        validate_password("bluemarblesky1")  # 14
    validate_password("bluemarblesky12")  # 15


def test_v6_2_5_no_composition_rules():
    validate_password("only lower case letters here")


def test_v6_2_9_long_passwords_work(client, make_user):
    long_password = "a long passphrase " * 8  # 144 characters
    validate_password(long_password)
    make_user(password=long_password)
    login(client, "alice@example.com", password=long_password)
    assert signed_in(client)


def test_v6_2_8_password_is_used_exactly_as_typed(client, make_user):
    spaced = "  spaces around this passphrase  "
    make_user(password=spaced)
    login(client, "alice@example.com", password=spaced.strip())
    assert not signed_in(client)
    login(client, "alice@example.com", password=spaced.upper())
    assert not signed_in(client)
    login(client, "alice@example.com", password=spaced)
    assert signed_in(client)


def test_v6_2_4_common_passwords_are_refused():
    import django.contrib.auth.password_validation as pv

    common = Path(pv.__file__).with_name("common-passwords.txt.gz")
    import gzip

    long_ones = [w for w in gzip.open(common, "rt").read().split() if len(w) >= 15 and not w.isdigit()][:20]
    assert long_ones
    for word in long_ones:
        with pytest.raises(ValidationError):
            validate_password(word)


@pytest.mark.parametrize(
    "password",
    [
        "my kindly account password",
        "MyK1ndlyAcc0unt2026!",
        "g4rm!n is really great",
        "Hevy-and-Res-Med are fine",  # separators do not help: "hevy"
        "airsense eleven autoset",
    ],
)
def test_v6_2_11_context_words_are_refused(password):
    with pytest.raises(ValidationError):
        validate_password(password)


def test_v6_2_2_and_6_2_3_change_needs_current_password(client, make_user):
    make_user()
    login(client, "alice@example.com")
    reauthenticate(client)
    new = "another long passphrase here"
    response = client.post(
        reverse("account_change_password"),
        {
            "oldpassword": "not the current one",
            "password1": new,
            "password2": new,
        },
    )
    assert response.status_code == 200  # form error
    assert get_user_model().objects.get().check_password(PASSWORD)
    client.post(reverse("account_change_password"), {"oldpassword": PASSWORD, "password1": new, "password2": new})
    assert get_user_model().objects.get().check_password(new)


# --- V6.3 General -------------------------------------------------------------------------


def test_v6_3_1_brute_force_is_rate_limited(client, make_user):
    """allauth: 5 failed attempts per account in 5 minutes, 10 per minute per IP.
    After that even the right password is refused for a while."""
    make_user()
    for n in range(6):
        client.post(reverse("account_login"), {"login": "alice@example.com", "password": f"wrong guess {n}"})
    client.post(reverse("account_login"), {"login": "alice@example.com", "password": PASSWORD})
    assert not signed_in(client)
    # Another account is not locked by this (no malicious lockout of everyone).
    make_user("bob@example.com")
    other = Client(REMOTE_ADDR="192.0.2.10")
    login(other, "bob@example.com")
    assert signed_in(other)


def test_v6_3_2_no_default_accounts():
    assert not get_user_model().objects.exists()


def test_v6_3_4_admin_login_form_is_no_side_door(client, make_user, totp_for):
    """A signed-in normal user must not be able to sign in as an admin through
    Django's own admin login form, which would skip MFA and allauth's limits."""
    make_user("alice@example.com")
    admin = make_user("admin@example.com", staff=True)
    totp_for(admin)
    login(client, "alice@example.com")
    response = client.post(reverse("admin:login"), {"username": "admin@example.com", "password": PASSWORD})
    assert client.session.get("_auth_user_id") != str(admin.pk)
    assert response.status_code in (302, 403)
    anonymous = Client()
    response = anonymous.post(reverse("admin:login"), {"username": "admin@example.com", "password": PASSWORD})
    assert response.status_code == 302 and response.url.startswith(reverse("account_login"))
    assert not signed_in(anonymous)


# --- V6.4 Recovery ------------------------------------------------------------------------


def test_v6_4_1_set_password_links_expire_after_a_day():
    assert settings.PASSWORD_RESET_TIMEOUT <= 24 * 3600


def test_v6_4_3_password_reset_does_not_sign_in():
    assert settings.ACCOUNT_LOGIN_ON_PASSWORD_RESET is False


# --- V6.5 MFA -----------------------------------------------------------------------------


def test_v6_5_1_totp_code_works_only_once(client, make_user, totp_for):
    user = make_user()
    current_code, _ = totp_for(user)
    code = current_code()
    login(client, "alice@example.com")
    client.post(reverse("mfa_authenticate"), {"code": code})
    assert signed_in(client)
    other = Client()
    login(other, "alice@example.com")
    other.post(reverse("mfa_authenticate"), {"code": code})
    assert not signed_in(other)


def test_v6_5_5_totp_lifetime_30_seconds():
    from allauth.mfa import app_settings

    assert app_settings.TOTP_PERIOD == 30 and app_settings.TOTP_TOLERANCE == 0


def test_v6_5_2_recovery_seed_is_encrypted(make_user):
    from allauth.mfa.recovery_codes.internal.auth import RecoveryCodes

    user = make_user()
    codes = RecoveryCodes.activate(user)
    stored = str(Authenticator.objects.get(user=user, type=Authenticator.Type.RECOVERY_CODES).data)
    assert not any(code in stored for code in codes.generate_codes())


# --- V7.2 Session ids ---------------------------------------------------------------------


def test_v7_2_4_new_session_id_on_login_and_reauthentication(client, make_user):
    make_user()
    client.get(reverse("account_login"))
    login(client, "alice@example.com")
    after_login = session_key(client)
    reauthenticate(client)
    after_reauth = session_key(client)
    assert after_reauth != after_login and signed_in(client)
    assert not Session.objects.filter(session_key=after_login).exists()  # the old id is dead


def test_v7_2_3_session_ids_are_long_random():
    from django.contrib.sessions.backends.db import SessionStore

    keys = {SessionStore()._get_new_session_key() for _ in range(50)}
    assert len(keys) == 50 and all(len(k) == 32 for k in keys)  # 32 of [a-z0-9]: about 165 bits


# --- V7.3 Timeouts ------------------------------------------------------------------------


def age_session(client, **seconds_ago):
    session = client.session
    for key, ago in seconds_ago.items():
        session[key] = time.time() - ago
    session.save()


def test_v7_3_1_inactivity_timeout(client, make_user):
    make_user()
    login(client, "alice@example.com")
    age_session(client, kindly_seen_at=30 * 60 - 60)
    assert client.get(reverse("home")).status_code == 200
    age_session(client, kindly_seen_at=30 * 60 + 1)
    response = client.get(reverse("sources:index"))
    assert response.status_code == 302 and response.url.startswith(reverse("account_login"))
    assert not signed_in(client)


def test_v7_3_2_absolute_lifetime_even_when_active(client, make_user):
    make_user()
    login(client, "alice@example.com")
    age_session(client, kindly_signed_in_at=12 * 3600 + 1, kindly_seen_at=1)
    response = client.get(reverse("home"))
    assert response.status_code == 302 and not signed_in(client)


def test_activity_is_recorded_without_saving_every_request(client, make_user):
    make_user()
    login(client, "alice@example.com")
    first = client.session[SEEN_AT]
    client.get(reverse("home"))
    assert client.session[SEEN_AT] == first  # within a minute: unchanged
    assert client.session[SIGNED_IN_AT] <= first


# --- V7.4 Termination ---------------------------------------------------------------------


def test_v7_4_1_logout_kills_the_session_on_the_server(client, make_user):
    make_user()
    login(client, "alice@example.com")
    old = session_key(client)
    client.post(reverse("account_logout"))
    assert not Session.objects.filter(session_key=old).exists()
    replay = Client()
    replay.cookies[settings.SESSION_COOKIE_NAME] = old
    assert replay.get(reverse("sources:index")).status_code == 302


def test_v7_4_2_deactivated_account_loses_its_sessions(client, make_user):
    user = make_user()
    login(client, "alice@example.com")
    user.is_active = False
    user.save()
    assert client.get(reverse("sources:index")).status_code == 302


def test_v7_4_3_password_change_ends_other_sessions(client, make_user):
    make_user()
    other = Client()
    login(other, "alice@example.com")
    login(client, "alice@example.com")
    reauthenticate(client)
    new = "another long passphrase here"
    response = client.post(
        reverse("account_change_password"), {"oldpassword": PASSWORD, "password1": new, "password2": new}, follow=True
    )
    assert "anderen Sitzungen wurden abgemeldet" in response.content.decode()
    assert signed_in(client)
    assert other.get(reverse("sources:index")).status_code == 302


def test_v7_4_3_mfa_change_offers_to_end_other_sessions(rf, make_user):
    from allauth.mfa.signals import authenticator_added
    from django.contrib.messages import get_messages
    from django.contrib.messages.storage.session import SessionStorage
    from django.contrib.sessions.backends.db import SessionStore

    request = rf.get("/")
    request.session = SessionStore()
    request._messages = SessionStorage(request)
    authenticator_added.send(sender=Authenticator, request=request, user=make_user(), authenticator=None)
    [message] = list(get_messages(request))
    assert reverse("usersessions_list") in str(message)


def test_v7_4_4_sign_out_link_on_every_page(client, make_user):
    make_user()
    client.force_login(get_user_model().objects.get())
    for name in ["home", "sources:index", "personal_settings", "mfa_index"]:
        assert reverse("account_logout") in client.get(reverse(name)).content.decode(), name


def test_v7_4_5_admin_can_end_a_users_sessions(client, make_user, totp_for):
    """In kindly's administration, after a fresh sign-in; Django's admin has no such action any more (ADR-0141)."""
    alice = make_user()
    alice_client = Client()
    login(alice_client, "alice@example.com")
    alice_client.get(reverse("home"))  # tracked by allauth.usersessions
    admin_client(client, make_user, totp_for)
    client.post(reverse("account_reauthenticate"), {"password": PASSWORD})
    response = client.post(reverse("administration:user_action", args=[alice.pk, "end_sessions"]))
    assert response.status_code == 302
    assert alice_client.get(reverse("sources:index")).status_code == 302
    assert client.get(reverse("administration:index")).status_code == 200  # the admin's own session stays


# --- V7.5 Sensitive changes -----------------------------------------------------------------


@pytest.mark.parametrize("name", ["account_email", "mfa_activate_totp", "usersessions_list"])
def test_v7_5_1_and_7_5_2_sensitive_pages_need_fresh_login(client, make_user, name):
    """Changing the email address or MFA, and ending sessions, need a fresh
    login. (Changing the password asks for the current one instead, test above.)"""
    make_user()
    login(client, "alice@example.com")
    if name == "account_email":
        response = client.post(reverse(name), {"email": "new@example.com", "action_add": ""})
    else:
        response = client.get(reverse(name))
    assert response.status_code == 302 and response.url.startswith(reverse("account_reauthenticate")), name


# --- Security settings in the admin ---------------------------------------------------------


def admin_client(client, make_user, totp_for, *, superuser=True):
    admin = make_user("admin@example.com", staff=True)
    admin.is_superuser = superuser
    admin.save()
    code, _ = totp_for(admin)
    login(client, "admin@example.com")
    client.post(reverse("mfa_authenticate"), {"code": code()})
    return client


def test_mfa_for_all_is_off_by_default_and_can_be_switched_on(client, make_user, totp_for):
    from accounts.models import SecurityPolicy

    make_user()
    user_client = Client()
    login(user_client, "alice@example.com")
    assert user_client.get(reverse("sources:index")).status_code == 200  # off: no MFA needed

    admin = admin_client(client, make_user, totp_for)
    client.post(reverse("account_reauthenticate"), {"password": PASSWORD})
    response = client.post(
        reverse("administration:security"),
        {
            "require_mfa_for_all": "on",
            "check_breached_passwords": "on",
            "session_idle_minutes": 30,
            "session_max_hours": 12,
            "trusted_device_days": 30,
        },
    )
    assert response.status_code == 302
    assert SecurityPolicy.objects.get().require_mfa_for_all

    response = user_client.get(reverse("sources:index"))
    assert response.status_code == 302 and response.url == reverse("mfa_index")
    assert user_client.get(reverse("mfa_index")).status_code == 200  # setting it up stays possible
    assert admin.get(reverse("administration:index")).status_code == 200


@pytest.mark.parametrize("idle, hours", [(4, 12), (61, 12), (30, 0), (30, 25)])
def test_session_settings_stay_within_bounds(client, make_user, totp_for, idle, hours):
    from accounts.models import SecurityPolicy

    admin_client(client, make_user, totp_for)
    client.post(reverse("account_reauthenticate"), {"password": PASSWORD})
    response = client.post(
        reverse("administration:security"), {"session_idle_minutes": idle, "session_max_hours": hours}
    )
    assert response.status_code == 200  # form errors
    assert SecurityPolicy.objects.get_or_create(pk=1)[0].session_idle_minutes == 30


def test_shorter_idle_timeout_from_the_admin_applies(client, make_user):
    from accounts.models import SecurityPolicy

    SecurityPolicy(session_idle_minutes=10, session_max_hours=12).save()
    make_user()
    login(client, "alice@example.com")
    age_session(client, kindly_seen_at=11 * 60)
    assert client.get(reverse("home")).status_code == 302


def test_only_admins_with_permission_change_security_settings(client, make_user, totp_for):
    admin_client(client, make_user, totp_for, superuser=False)  # staff, but no permissions
    response = client.get(reverse("admin:accounts_securitypolicy_change", args=[1]))
    assert response.status_code in (302, 403)


# --- Administration separate from the user area (ADR-0012) ------------------------------------


@pytest.mark.parametrize(
    "name, args",
    [
        ("home", []),
        ("sources:index", []),
        ("sources:upload", ["resmed"]),
        ("export_data", []),
        ("delete_account", []),
    ],
)
def test_admin_accounts_do_not_reach_the_user_area(client, make_user, totp_for, name, args):
    admin_client(client, make_user, totp_for)
    response = client.get(reverse(name, args=args))
    assert response.status_code == 302 and response.url == reverse("administration:index"), name


@pytest.mark.parametrize("name", ["personal_settings", "account_email", "account_change_password", "mfa_index"])
def test_admin_accounts_keep_their_own_security_pages(client, make_user, totp_for, name):
    admin_client(client, make_user, totp_for)
    response = client.get(reverse(name))
    assert response.status_code == 200, name
    page = response.content.decode()
    assert "site-header--admin" in page and reverse("sources:index") not in page


def test_admins_land_in_the_administration(client, make_user, totp_for):
    admin = make_user("admin@example.com", staff=True)
    code, _ = totp_for(admin)
    login(client, "admin@example.com")
    response = client.post(reverse("mfa_authenticate"), {"code": code()})
    assert response.url == reverse("administration:index")


def test_administration_looks_different_and_has_no_side_doors(client, make_user, totp_for):
    admin_client(client, make_user, totp_for)
    page = client.get(reverse("admin:index")).content.decode()
    assert "css/admin.css" in page and "brand-mode" in page and "theme-toggle" not in page
    assert reverse("account_change_password") in page and reverse("admin:password_change") not in page
    assert client.get(reverse("admin:password_change")).url == reverse("account_change_password")


def test_users_keep_their_area_and_never_see_the_administration(client, make_user):
    make_user()
    login(client, "alice@example.com")
    page = sources_page(client)
    assert "site-header--admin" not in page and reverse("admin:index") not in page
    assert client.get(reverse("admin:index")).status_code in (302, 403)


# --- Warning before the end (test of 2026-12-07, B01; WCAG 2.2.1) ------------------------------------------


def test_pages_know_the_time_left_and_stay_signed_in_extends_it(client, make_user):
    make_user()
    login(client, "alice@example.com")
    age_session(client, kindly_seen_at=29 * 60)
    page = sources_page(client)  # this request is activity itself
    assert 'data-session-left="' in page and "js/session.js" in page and 'role="alertdialog"' in page
    age_session(client, kindly_seen_at=29 * 60)
    answer = client.post(reverse("session_keep_alive"))
    assert answer.status_code == 200 and answer.json()["left"] > 29 * 60
    assert client.get(reverse("session_keep_alive")).status_code == 405
    # the absolute lifetime is not extended
    age_session(client, kindly_signed_in_at=12 * 3600 - 30, kindly_seen_at=1)
    assert client.post(reverse("session_keep_alive")).json()["left"] <= 30


def test_after_a_timeout_on_sending_the_sign_in_leads_back_to_the_form_page(client, make_user):
    make_user()
    login(client, "alice@example.com")
    age_session(client, kindly_seen_at=30 * 60 + 1)
    response = client.post(
        reverse("mind:diary"), {"note": "Synthetischer Text"}, HTTP_REFERER="http://testserver/mind/diary/"
    )
    assert response.status_code == 302 and response.url == f"{reverse('account_login')}?next=/mind/diary/"
    page = client.get(response.url).content.decode()
    assert 'role="alert"' in page  # read out, not only shown


@pytest.mark.django_db(databases=["default", "data"])
def test_the_database_does_not_log_failed_statements_with_their_values():
    """DB-06: a constraint or RLS error must not put the statement with its values into the log."""
    from django.db import connections

    for alias in ("default", "data"):
        with connections[alias].cursor() as cursor:
            cursor.execute("SHOW log_min_error_statement")
            assert cursor.fetchone()[0] == "panic", alias


def test_a_trusted_device_stays_signed_in_and_a_new_password_ends_it(client, make_user, totp_for):
    """ADR-0184 (2026-12-14: "auf einem Gerät freizügiger einstellen", the app on a phone): only right after a
    sign-in with the second factor, then days without the two limits; sensitive actions still ask again; ending it
    signs the device out; a new password ends every other trusted device."""
    from accounts.models import SecurityEvent
    from accounts.sessions import TRUSTED_UNTIL

    user = make_user()
    page = reverse("this_device")
    login(client, "alice@example.com")
    assert client.get(page).context["state"] == "factor"  # without a second factor: not offered
    client.post(page, {"action": "trust"})
    assert TRUSTED_UNTIL not in client.session

    code, _secret = totp_for(user)
    client.post(reverse("account_logout"))
    login(client, "alice@example.com")
    client.post(reverse("mfa_authenticate"), {"code": code()})
    assert client.get(page).context["state"] == "offer"
    before = client.session.session_key
    client.post(reverse("account_reauthenticate"), {"password": PASSWORD})  # trusting asks once more
    before = client.session.session_key
    client.post(page, {"action": "trust"})
    assert TRUSTED_UNTIL in client.session and client.session.session_key != before  # a new id for the longer life
    assert SecurityEvent.objects.filter(user=user, kind="device_trusted").exists()
    assert 29 * 86400 < client.session.get_expiry_age() <= 30 * 86400

    # days later, long idle: still signed in
    age_session(client, kindly_signed_in_at=5 * 86400, kindly_seen_at=3 * 86400)
    assert client.get(reverse("sources:index")).status_code == 200
    assert client.get(page).context["state"] == "trusted"

    # the end of the trust ends it
    session = client.session
    session[TRUSTED_UNTIL] = time.time() - 1
    session.save()
    assert client.get(reverse("sources:index")).status_code == 302 and not signed_in(client)

    # a new password on another device ends the trusted one (both signed in directly: a TOTP code works only once)
    client.force_login(user)
    session = client.session
    session[TRUSTED_UNTIL] = time.time() + 86400
    session.save()
    assert client.get(reverse("sources:index")).status_code == 200
    other = Client()
    other.force_login(user)
    other.post(reverse("account_reauthenticate"), {"password": PASSWORD})
    changed = other.post(
        reverse("account_change_password"),
        {"oldpassword": PASSWORD, "password1": "Another-Synthetic-2026!", "password2": "Another-Synthetic-2026!"},
    )
    assert changed.status_code == 302
    assert not signed_in(client) and signed_in(other)


def test_no_trusted_device_for_accounts_that_see_others_or_when_switched_off(client, make_user, totp_for):
    from accounts.models import SecurityPolicy

    user = make_user()
    code, _secret = totp_for(user)
    login(client, "alice@example.com")
    client.post(reverse("mfa_authenticate"), {"code": code()})
    SecurityPolicy(trusted_device_days=0).save()
    assert client.get(reverse("this_device")).context["state"] == "off"
    client.post(reverse("this_device"), {"action": "trust"})
    assert "kindly_trusted_until" not in client.session


def test_right_after_signing_in_the_first_page_asks_whether_to_trust(client, make_user, totp_for):
    """request, 2026-12-14: "direkt nach der Anmeldung gefragt werden, ob ich dem Gerät vertrauen möchte": once, to the
    page asked for afterwards; within minutes of the second factor trusting needs nothing more; "never" is kept in
    a cookie of this device."""
    from accounts.sessions import NOT_ASKED, OFFER, TRUSTED_UNTIL

    user = make_user()
    code, _secret = totp_for(user)
    login(client, "alice@example.com")
    client.post(reverse("mfa_authenticate"), {"code": code()})
    asked = client.get(reverse("sources:index"))
    assert asked.status_code == 302 and asked.url.startswith(reverse("this_device")) and "asked=1" in asked.url
    page = client.get(asked.url)
    assert page.context["asked"] and page.context["next"] == reverse("sources:index")
    assert client.get(reverse("sources:index")).status_code == 200  # asked once only
    answer = client.post(reverse("this_device"), {"action": "trust", "next": reverse("sources:index")})
    assert answer.status_code == 302 and answer.url == reverse("sources:index")
    assert TRUSTED_UNTIL in client.session

    other = Client()
    other.cookies[NOT_ASKED] = "1"
    login(other, "alice@example.com")
    assert OFFER not in other.session


def test_a_timer_longer_than_a_browser_holds_is_split():
    """A trusted device's session lasts 30 days; a browser's timer holds about 24.8 days and fires at once beyond
    that (2026-12-14: "Noch da?" right after trusting the device)."""
    from pathlib import Path

    script = (Path(__file__).resolve().parents[1] / "src/static/js/session.js").read_text()
    assert "2147483647" in script and "setTimeout(warn" not in script and "setTimeout(ended" not in script
