"""
Closed beta: sign-up only with an invitation, managed in the administration
(ADR-0073); reports from the beta banner with an image of the page
(ADR-0074). All accounts and texts synthetic.
"""

import gzip
from datetime import timedelta

import pytest
from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from accounts.models import InviteLink
from feedback.models import Feedback
from test_administration import admin  # noqa: F401 - fixture
from test_sharing import signed_in

pytestmark = pytest.mark.django_db
User = get_user_model()
PASS = "a synthetic long passphrase 42"


def _link(**fields):
    values = {"label": "Beta round 1", "max_uses": 2, "expires_at": timezone.now() + timedelta(days=7)}
    values.update(fields)
    return InviteLink.objects.create(**values)


def _sign_up(client, email):
    return client.post(reverse("account_signup"), {"email": email, "password1": PASS, "password2": PASS})


def test_no_sign_up_without_an_invitation(client):
    page = client.get(reverse("account_signup")).content.decode()
    assert "nur mit Einladung" in page
    _sign_up(client, "nobody@example.com")
    assert not User.objects.filter(email="nobody@example.com").exists()
    # professionals too, during the beta
    assert client.get(reverse("signup_professional")).templates[0].name == "account/signup_closed.html"
    login_page = client.get(reverse("account_login")).content.decode()
    assert reverse("account_signup") not in login_page and reverse("signup_professional") not in login_page
    assert "nur mit einer Einladung" in login_page


def test_an_invitation_link_opens_sign_up_as_often_as_allowed():
    link = _link()
    for n, email in enumerate(["one@example.com", "two@example.com"], start=1):
        client = Client()
        response = client.get(reverse("invite_link", args=[link.token]))
        assert response.url == reverse("account_signup")
        assert "Du bist eingeladen" in client.get(response.url).content.decode()
        _sign_up(client, email)
        person = User.objects.get(email=email)
        assert person.invite_link_use.link == link
        link.refresh_from_db()
        assert link.uses == n
    assert len(mail.outbox) == 2  # each confirms their own address
    client = Client()
    response = client.get(reverse("invite_link", args=[link.token]))
    assert response.status_code == 410 and "so oft verwendet" in response.content.decode()
    _sign_up(client, "three@example.com")
    assert not User.objects.filter(email="three@example.com").exists()


@pytest.mark.parametrize(
    "fields, words",
    [
        ({"expires_at": timezone.now() - timedelta(minutes=1)}, "abgelaufen"),
        ({"revoked_at": timezone.now()}, "zurückgezogen"),
    ],
)
def test_expired_or_withdrawn_links(fields, words):
    link = _link(**fields)
    response = Client().get(reverse("invite_link", args=[link.token]))
    assert response.status_code == 410 and words in response.content.decode()
    assert Client().get(reverse("invite_link", args=["unknown-token"])).status_code == 410


def test_a_link_for_professionals():
    link = _link(account_type=InviteLink.PROFESSIONAL)
    client = Client()
    assert client.get(reverse("invite_link", args=[link.token])).url == reverse("signup_professional")
    client.post(
        reverse("signup_professional"),
        {
            "email": "doc@example.com",
            "password1": PASS,
            "password2": PASS,
            "first_name": "Dr. Synthetic",
            "profession": "doctor",
            "statement": "on",
            "address": "sie",
        },
    )
    doc = User.objects.get(email="doc@example.com")
    assert doc.is_professional and doc.review == "pending"  # the statement is still checked (ADR-0035)
    # a link for professionals does not open the personal sign-up
    other = _link(account_type=InviteLink.PROFESSIONAL)
    client = Client()
    client.get(reverse("invite_link", args=[other.token]))
    _sign_up(client, "person@example.com")
    assert not User.objects.filter(email="person@example.com").exists()


def test_administration_creates_and_withdraws_links(admin):  # noqa: F811
    response = admin.post(
        reverse("administration:invitation_new"),
        {"label": "Familie", "account_type": "person", "max_uses": 5, "days": 10},
    )
    link = InviteLink.objects.get(label="Familie")
    assert link.max_uses == 5 and link.created_by == admin.account
    assert abs(link.expires_at - (timezone.now() + timedelta(days=10))) < timedelta(minutes=1)
    # shown once after creating it; the list itself shows no link (ADR-0152, AP6)
    page = response.content.decode()
    assert f"/invite/{link.token}/" in page and "Kopieren" in page
    assert link.token not in admin.get(reverse("administration:invitations")).content.decode()
    admin.post(reverse("administration:invitation_revoke", args=[link.pk]))
    link.refresh_from_db()
    assert link.state() == "revoked"


def test_personal_invitation_as_a_link_instead_of_a_mail(admin):  # noqa: F811
    page = admin.post(reverse("administration:invite"), {"email": "kim@example.com", "delivery": "link"})
    assert len(mail.outbox) == 0
    person = User.objects.get(email="kim@example.com")
    assert not person.has_usable_password()
    url = page.context["url"]
    assert "/accounts/password/reset/key/" in url and url in page.content.decode()
    again = admin.post(reverse("administration:user_invitation_link", args=[person.pk]))
    assert again.status_code == 200 and "/accounts/password/reset/key/" in again.context["url"]


def test_the_badge_and_a_report_with_an_image(make_user):
    """ADR-0110: a badge next to the word mark, no banner; "Report a bug" in the head only (ADR-0167, E8)."""
    make_user("bea@example.com")
    client = signed_in("bea@example.com")
    page = client.get(reverse("home")).content.decode()
    assert 'class="beta-badge"' in page and "feedback.js" in page and "beta-banner" not in page
    assert page.count("data-feedback-open") == 1
    html = "<!DOCTYPE html><html><body><h1>Heute</h1><p>Ruhepuls 58</p></body></html>"
    image = gzip.compress(html.encode())
    from django.core.files.uploadedfile import SimpleUploadedFile

    response = client.post(
        reverse("feedback:submit"),
        {
            "text": "Der Knopf Speichern reagiert nicht.",
            "path": "/values/?range=90",
            "viewport": "390x844",
            "scroll": "420",
            "with_snapshot": "yes",
            "snapshot": SimpleUploadedFile("page.html.gz", image),
        },
    )
    assert response.json() == {"ok": True}
    report = Feedback.objects.get()
    assert report.path == "/values/?range=90" and report.viewport == "390x844" and report.scroll == 420
    assert gzip.decompress(bytes(report.snapshot)).decode() == html
    # without the tick no image, even if one is sent
    client.post(reverse("feedback:submit"), {"text": "Noch etwas", "snapshot": SimpleUploadedFile("p.gz", image)})
    assert Feedback.objects.get(text="Noch etwas").snapshot is None
    assert client.post(reverse("feedback:submit"), {"text": " "}).status_code == 400


def test_the_administration_reads_reports_and_their_images_safely(admin, make_user):  # noqa: F811
    person = make_user("bea@example.com")
    html = "<!DOCTYPE html><html><body><p>Seite</p><script>alert(1)</script></body></html>"
    report = Feedback.objects.create(
        user=person, text="Diagramm leer", path="/values/", viewport="1280x800", snapshot=gzip.compress(html.encode())
    )
    inbox = admin.get(reverse("administration:feedback")).content.decode()
    assert "Diagramm leer" in inbox
    detail = admin.get(reverse("administration:feedback_detail", args=[report.pk])).content.decode()
    assert "sandbox" in detail and 'width="1280"' in detail
    image = admin.get(reverse("administration:feedback_snapshot", args=[report.pk]))
    csp = image["Content-Security-Policy"]
    assert csp.startswith("sandbox;") and "script-src" not in csp and "default-src 'none'" in csp
    assert image["X-Frame-Options"] == "SAMEORIGIN" and image.content.decode() == html
    admin.post(
        reverse("administration:feedback_detail", args=[report.pk]),
        {"status": "planned", "kind": "bug", "note": "Nächste Version"},
    )
    report.refresh_from_db()
    assert report.status == "planned" and report.kind == "bug"


def test_people_cannot_read_reports(make_user):
    person = make_user("bea@example.com")
    report = Feedback.objects.create(user=person, text="x", snapshot=gzip.compress(b"<p>x</p>"))
    client = signed_in("bea@example.com")
    assert client.get(reverse("administration:feedback_snapshot", args=[report.pk])).status_code in (302, 403)


def test_old_page_images_are_removed(make_user):
    from accounts.management.commands.housekeeping import run_once

    person = make_user("bea@example.com")
    old = Feedback.objects.create(user=person, text="alt", snapshot=gzip.compress(b"<p>x</p>"))
    Feedback.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=91))
    fresh = Feedback.objects.create(user=person, text="neu", snapshot=gzip.compress(b"<p>x</p>"))
    from conftest import db_role

    with db_role("kindly_owner"):  # as in the housekeeping container
        run_once()
    old.refresh_from_db()
    fresh.refresh_from_db()
    assert old.snapshot is None and old.text == "alt" and fresh.snapshot is not None


def test_a_report_becomes_an_issue_without_the_person(admin, make_user, settings):  # noqa: F811
    from urllib.parse import parse_qs, urlparse

    settings.KINDLY_ISSUE_URL = "https://git.example.org/me/kindly/issues/new"
    person = make_user("bea@example.com")
    report = Feedback.objects.create(
        user=person,
        text="Speichern reagiert nicht\nauf dem Handy",
        path="/enter/",
        viewport="390x844",
        version="v0.2.0",
        snapshot=gzip.compress(b"<p>x</p>"),
    )
    page = admin.get(reverse("administration:feedback_detail", args=[report.pk]))
    url = page.context["issue_new"]
    assert url.startswith("https://git.example.org/me/kindly/issues/new?")
    query = parse_qs(urlparse(url).query)
    assert query["title"] == ["Speichern reagiert nicht"]
    body = query["body"][0]
    assert f"kindly-Rückmeldung #{report.pk}" in body and "/enter/" in body and "v0.2.0" in body
    assert "bea@example.com" not in url and "<p>x</p>" not in url
    admin.post(
        reverse("administration:feedback_detail", args=[report.pk]),
        {"status": "planned", "kind": "bug", "issue": "12", "note": ""},
    )
    report.refresh_from_db()
    assert report.issue == 12
    detail = admin.get(reverse("administration:feedback_detail", args=[report.pk])).content.decode()
    assert "https://git.example.org/me/kindly/issues/12" in detail
    settings.KINDLY_ISSUE_URL = ""  # an installation without a tracker: no button (ADR-0193)
    report.issue = None
    report.save()
    page = admin.get(reverse("administration:feedback_detail", args=[report.pk]))
    assert page.context["issue_new"] == "" and "Als Issue übernehmen" not in page.content.decode()


def test_no_account_is_left_behind_when_the_mail_fails(monkeypatch):
    """Production, first invitation: the mail server was unreachable and the
    account stayed without an invitation."""
    from django.core.management import call_command

    from accounts import invitations

    def broken(*args, **kwargs):
        raise OSError("Temporary failure in name resolution")

    monkeypatch.setattr(invitations, "send_invitation", broken)
    with pytest.raises(OSError):
        call_command("invite_user", "root@example.com", "--superuser")
    assert not User.objects.filter(email="root@example.com").exists()


def test_invite_command_resends_or_prints_the_link(make_user):
    from io import StringIO

    from django.core.management import CommandError, call_command

    out = StringIO()
    call_command("invite_user", "root@example.com", "--superuser", "--link", stdout=out)
    root = User.objects.get(email="root@example.com")
    assert root.is_superuser and not root.has_usable_password() and len(mail.outbox) == 0
    assert "/accounts/password/reset/key/" in out.getvalue()
    call_command("invite_user", "root@example.com", "--resend", stdout=StringIO())
    assert len(mail.outbox) == 1 and mail.outbox[0].to == ["root@example.com"]
    out = StringIO()
    call_command("invite_user", "root@example.com", "--resend", "--link", stdout=out)
    assert "/accounts/password/reset/key/" in out.getvalue() and len(mail.outbox) == 1
    with pytest.raises(CommandError, match="--resend"):
        call_command("invite_user", "root@example.com")
    make_user("done@example.com")
    with pytest.raises(CommandError, match="already has a password"):
        call_command("invite_user", "done@example.com", "--resend")


def test_a_missing_second_factor_is_explained_not_dead_links(client, make_user, totp_for):
    """An administration account without a second factor was sent back to the
    two-factor page by every link, without a word why (production, first admin)."""
    from conftest import login

    make_user("root@example.com", staff=True)
    login(client, "root@example.com")
    page = client.get(reverse("administration:users"), follow=True)
    assert page.redirect_chain[-1][0] == reverse("mfa_index")
    html = page.content.decode()
    assert "Richte zuerst einen zweiten Faktor ein" in html
    assert reverse("administration:users") not in html  # no menu that only bounces back
    assert reverse("account_logout") in html
    # the same for everybody once the security settings ask for it
    from accounts import policy
    from accounts.models import SecurityPolicy

    SecurityPolicy.objects.update_or_create(pk=1, defaults={"require_mfa_for_all": True})
    policy.forget()
    make_user("kim@example.com")
    other = Client()
    login(other, "kim@example.com")
    html = other.get(reverse("home"), follow=True).content.decode()
    assert "kindly bittet jedes Konto" in html and 'id="feedback-dialog"' not in html


def test_the_user_overview_for_operation(admin, make_user):  # noqa: F811
    """Who, which kind, whether they can sign in, how they came, when last
    used (ADR-0076); nothing about health or modules."""
    link = _link(label="Familie", max_uses=3)
    client = Client()
    client.get(reverse("invite_link", args=[link.token]))
    _sign_up(client, "via-link@example.com")  # email not confirmed yet
    admin.post(reverse("administration:invite"), {"email": "personal@example.com", "delivery": "link"})
    locked = make_user("locked@example.com", modules=["menopause", "pain"])
    locked.is_active = False
    locked.save()
    page = admin.get(reverse("administration:users")).content.decode()
    assert "via-link@example.com" in page and "Familie" in page and "E-Mail nicht bestätigt" in page
    assert "persönlich" in page and "admin@example.com" in page  # who invited personally
    assert "gesperrt" in page and "Wechseljahre" not in page and "Schmerz" not in page
    by_link = admin.get(reverse("administration:users") + f"?link={link.pk}").content.decode()
    assert "via-link@example.com" in by_link and "personal@example.com" not in by_link
    invited = admin.get(reverse("administration:users") + "?status=invited").content.decode()
    assert "personal@example.com" in invited and "via-link@example.com" not in invited
    detail = admin.get(reverse("administration:invitation", args=[link.pk])).content.decode()
    assert "via-link@example.com" in detail and "1 / 3" in detail
    person = User.objects.get(email="via-link@example.com")
    account = admin.get(reverse("administration:user", args=[person.pk])).content.decode()
    assert "Einladungslink „Familie“" in account


def test_an_admin_without_rights_is_told_and_can_be_given_them(client, make_user, totp_for):
    """The first admin in production had broken off before the rights were
    set: menu with only the overview and no word why."""
    from io import StringIO

    from django.core.management import call_command

    from conftest import login

    root = make_user("root@example.com", staff=True)
    code, _secret = totp_for(root)
    login(client, "root@example.com")
    client.post(reverse("mfa_authenticate"), {"code": code()})
    page = client.get(reverse("administration:index")).content.decode()
    assert "noch keine Rechte" in page and reverse("administration:invitations") not in page
    call_command("invite_user", "root@example.com", "--grant", "--superuser", stdout=StringIO())
    root.refresh_from_db()
    assert root.is_superuser
    page = client.get(reverse("administration:index")).content.decode()
    assert "noch keine Rechte" not in page and reverse("administration:invitations") in page


def test_superuser_rights_come_with_the_account(monkeypatch):
    from django.core.management import call_command

    from accounts import invitations

    def broken(*args, **kwargs):
        raise OSError("mail server unreachable")

    monkeypatch.setattr(invitations, "send_invitation", broken)
    with pytest.raises(OSError):
        call_command("invite_user", "root@example.com", "--superuser")
    assert not User.objects.filter(email="root@example.com").exists()
    call_command("invite_user", "root@example.com", "--superuser", "--link", stdout=__import__("io").StringIO())
    assert User.objects.get(email="root@example.com").is_superuser


def test_changing_the_email_with_a_second_factor_asks_for_it_again(client, make_user, totp_for):
    """allauth refused new addresses on accounts with a second factor; kindly
    allows the change right after the factor was asked again (ADR-0078)."""
    import time

    from conftest import PASSWORD, login

    person = make_user("kim@example.com")
    code, _secret = totp_for(person)
    login(client, "kim@example.com")
    client.post(reverse("mfa_authenticate"), {"code": code()})
    # the factor was used at sign-in, but long ago
    session = client.session
    for record in session["account_authentication_methods"]:
        record["at"] = time.time() - 3600
    session.save()
    response = client.get(reverse("account_email"))
    assert response.status_code == 302 and response.url.startswith(reverse("mfa_reauthenticate"))
    # what allauth's page records after the factor was entered again (the
    # same TOTP code is not accepted twice within its 30 seconds)
    session = client.session
    session["account_authentication_methods"].append(
        {"method": "mfa", "at": time.time(), "reauthenticated": True, "type": "totp"}
    )
    session.save()
    client.post(reverse("account_reauthenticate"), {"password": PASSWORD})
    page = client.get(reverse("account_email"))
    assert page.status_code == 200
    client.post(reverse("account_email"), {"email": "kim.new@example.com", "action_add": ""})
    new = EmailAddress.objects.get(email="kim.new@example.com")
    assert not new.verified  # replaces the old one only once confirmed by mail
    assert any("kim.new@example.com" in m.to for m in mail.outbox)


def _reload_urls():
    """allauth decides its passkey URLs once, when its URL module loads."""
    import importlib

    import allauth.mfa.urls
    import allauth.urls
    from django.urls import clear_url_caches

    import config.urls

    for module in (allauth.mfa.urls, allauth.urls, config.urls):
        importlib.reload(module)
    clear_url_caches()


def test_passkeys_where_kindly_has_a_domain(client):
    """Production (KINDLY_WEBAUTHN): sign in with a passkey, set one up under
    plain words (ADR-0078)."""
    from django.test import override_settings

    from conftest import login

    with override_settings(MFA_SUPPORTED_TYPES=["totp", "recovery_codes", "webauthn"], MFA_PASSKEY_LOGIN_ENABLED=True):
        _reload_urls()
        try:
            page = client.get(reverse("account_login")).content.decode()
            assert "Mit einem Passkey anmelden" in page and "webauthn.js" in page
            from allauth.account.models import EmailAddress
            from django.contrib.auth import get_user_model

            from conftest import PASSWORD

            kim = get_user_model().objects.create_user(email="kim@example.com", password=PASSWORD)
            EmailAddress.objects.create(user=kim, email=kim.email, primary=True, verified=True)
            login(client, "kim@example.com")
            page = client.get(reverse("mfa_index")).content.decode()
            assert "Passkeys und Sicherheitsschlüssel" in page and reverse("mfa_add_webauthn") in page
        finally:
            pass
    _reload_urls()
