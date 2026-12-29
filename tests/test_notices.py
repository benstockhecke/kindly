"""Announcements and the maintenance mode (ADR-0146). Synthetic data."""

from datetime import timedelta

import pytest
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from conftest import login
from test_blocks import admin

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _maintenance_folder(settings, tmp_path):
    settings.KINDLY_MAINTENANCE_DIR = str(tmp_path / "maintenance")
    return tmp_path / "maintenance"


def announce(**values):
    from notices.models import Announcement

    groups = values.pop("groups", [])
    found = Announcement.objects.create(**{"title": "Synthetic notice", "text": "Line one\nLine two", **values})
    found.groups.set(groups)
    return found


def page(client, name="home"):
    return client.get(reverse(name)).content.decode()


# --- Announcements -------------------------------------------------------------------------------------------


def test_an_announcement_is_shown_until_closed(make_user, client):
    make_user("alice@example.com")
    login(client, "alice@example.com")
    a = announce()
    assert "Synthetic notice" in page(client) and "Line one<br>Line two" in page(client)
    client.post(reverse("notices:dismiss", args=[a.pk]), {"next": "https://evil.example/"})
    assert "Synthetic notice" not in page(client)


def test_who_sees_an_announcement(make_user):
    from accounts import groups as G
    from accounts.models import PersonGroup
    from notices.models import Announcement
    from notices.service import for_request

    alice, bob = make_user("alice@example.com"), make_user("bob@example.com")
    pro = make_user("pro@example.com", kind="professional")
    testers = PersonGroup.objects.create(name="Synthetic testers")
    G.add(testers, alice)
    now = timezone.now()
    announce(title="all")
    announce(title="persons", audience=Announcement.PERSONS)
    announce(title="pros", audience=Announcement.PROFESSIONALS)
    announce(title="testers", audience=Announcement.GROUPS, groups=[testers])
    announce(title="later", starts_at=now + timedelta(days=1))
    announce(title="over", starts_at=now - timedelta(days=2), ends_at=now - timedelta(days=1))
    announce(title="public", public=True)

    def seen(user):
        request = type("R", (), {"user": user, "session": {}})()
        return {a.title for a in for_request(request)}

    assert seen(alice) == {"all", "persons", "testers", "public"}
    assert seen(bob) == {"all", "persons", "public"}
    assert seen(pro) == {"all", "pros", "public"}
    from django.contrib.auth.models import AnonymousUser

    assert seen(AnonymousUser()) == {"public"}


def test_before_signing_in_and_closing_in_the_session(client):
    a = announce(title="Maintenance on Saturday", public=True)
    announce(title="Only for accounts")
    login_page = page(client, "account_login")
    assert "Maintenance on Saturday" in login_page and "Only for accounts" not in login_page
    client.post(reverse("notices:dismiss", args=[a.pk]), {"next": reverse("account_login")})
    assert "Maintenance on Saturday" not in page(client, "account_login")


def test_a_window_and_a_strip_that_stays(make_user, client):
    from notices.models import Announcement

    make_user("alice@example.com")
    login(client, "alice@example.com")
    w = announce(title="Read me first", display=Announcement.WINDOW)
    s = announce(title="Stays", dismissible=False)
    html = page(client)
    assert "data-announcement-window" in html and "js/notices.js" in html
    client.post(reverse("notices:dismiss", args=[s.pk]))
    assert "Stays" in page(client)  # cannot be closed
    client.post(reverse("notices:dismiss", args=[w.pk]))
    assert "data-announcement-window" not in page(client)


def test_the_database_keeps_the_rules():
    from django.db import IntegrityError, transaction

    from notices.models import Announcement

    for values in (
        {"display": Announcement.WINDOW, "dismissible": False},
        {"public": True, "audience": Announcement.PERSONS},
        {"ends_at": timezone.now() - timedelta(days=1)},
    ):
        with pytest.raises(IntegrityError), transaction.atomic():
            announce(**values)


def test_announcements_in_the_administration(make_user, totp_for):
    from notices.models import Announcement

    root = admin(make_user, totp_for)
    assert root.get(reverse("administration:operations")).status_code == 200
    form = root.get(reverse("administration:announcement_new") + "?template=maintenance").content.decode()
    assert "Wartung" in form
    from accounts.models import PersonGroup

    PersonGroup.objects.create(name="Synthetic testers")
    assert "Synthetic testers" in root.get(reverse("administration:announcement_new")).content.decode()
    response = root.post(
        reverse("administration:announcement_new"),
        {
            "title": "Synthetic maintenance",
            "text": "Saturday",
            "kind": "maintenance",
            "display": "banner",
            "starts_at": timezone.localtime().strftime("%Y-%m-%dT%H:%M"),
            "ends_at": "",
            "audience": "groups",
            "dismissible": "on",
        },
    )
    assert response.status_code == 200 and not Announcement.objects.exists()  # groups chosen, but none
    response = root.post(
        reverse("administration:announcement_new"),
        {
            "title": "Synthetic maintenance",
            "text": "Saturday",
            "kind": "maintenance",
            "display": "window",
            "starts_at": timezone.localtime().strftime("%Y-%m-%dT%H:%M"),
            "ends_at": "",
            "audience": "all",
        },
    )
    assert response.status_code == 302
    a = Announcement.objects.get()
    assert a.dismissible  # a window can always be closed
    root.post(reverse("administration:announcement_action", args=[a.pk]), {"action": "end"})
    a.refresh_from_db()
    assert a.state() == "over"
    assert "Synthetic maintenance" in root.get(reverse("administration:operations")).content.decode()
    # nobody in the administration sees announcements as a person does
    assert "data-announcement-window" not in page(root, "administration:index")


def test_the_dismissals_are_deleted_with_the_account(make_user):
    from notices.models import Dismissal

    alice = make_user("alice@example.com")
    Dismissal.objects.create(announcement=announce(), user=alice)
    alice.delete()
    assert not Dismissal.objects.exists()


# --- Maintenance mode ------------------------------------------------------------------------------------------


def test_switching_writes_the_files_caddy_reads(_maintenance_folder, make_user, totp_for):
    from notices import maintenance

    root = admin(make_user, totp_for)
    response = root.post(
        reverse("administration:maintenance_change"),
        {"action": "on", "message": "Synthetic update", "until": "2026-12-12T22:00", "confirm_word": "WARTUNG"},
    )
    assert response.status_code == 302
    folder = _maintenance_folder
    assert (folder / "on").exists() and len((folder / "bypass").read_text()) >= 24
    html = (folder / "page.html").read_text()
    assert "Synthetic update" in html and "22:00" in html and "/static/" not in html  # self-contained
    assert response.cookies[maintenance.COOKIE].value == (folder / "bypass").read_text()
    token = (folder / "bypass").read_text()
    assert (folder / "pass" / f"{token}.token").exists()  # what Caddy looks for
    page_html = root.get(reverse("administration:operations")).content.decode()
    assert f"/maintenance/pass/{token}/" in page_html and "Dieser Browser hat Zugang" in page_html
    # a new text keeps the token
    root.post(reverse("administration:maintenance_change"), {"action": "text", "message": "Later", "until": ""})
    assert (folder / "bypass").read_text() == token and "Later" in (folder / "page.html").read_text()
    root.post(reverse("administration:maintenance_change"), {"action": "off"})
    assert not (folder / "on").exists() and not (folder / "bypass").exists()
    assert not list((folder / "pass").glob("*.token"))  # an old access link does not work next time


def test_the_maintenance_page_survives_an_update(_maintenance_folder):
    """The mode is only files on the volume: a new release (a new process) finds it as it was."""
    from notices import maintenance

    maintenance.switch_on("Synthetic", None, by="test")
    import importlib

    importlib.reload(maintenance)
    assert maintenance.is_on() and maintenance.status()["message"] == "Synthetic"


def test_only_the_right_switches_maintenance(make_user, totp_for, _maintenance_folder):
    viewer = admin(make_user, totp_for, "view@example.com", superuser=False, roles=["Prüfung"])
    assert viewer.get(reverse("administration:operations")).status_code == 200
    response = viewer.post(reverse("administration:maintenance_change"), {"action": "on"})
    assert response.status_code == 403 and not (_maintenance_folder / "on").exists()
    person = Client()
    make_user("alice@example.com")
    login(person, "alice@example.com")
    assert person.get(reverse("administration:operations")).status_code in (302, 403)


def test_the_command(_maintenance_folder, capsys):
    from django.core.management import call_command

    call_command("maintenance", "on", "--message", "Synthetic", "--until", "2026-12-12 22:00")
    assert "/maintenance/pass/" in capsys.readouterr().out and (_maintenance_folder / "on").exists()
    call_command("maintenance", "status")
    assert capsys.readouterr().out.startswith("on since")
    call_command("maintenance", "off")
    assert not (_maintenance_folder / "on").exists()


def test_caddy_serves_the_page_before_everything_else():
    """The snippet is imported into both Caddyfiles before any other handler."""
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent / "docker/caddy"
    snippet = (root / "maintenance.caddy").read_text()
    assert "/srv/maintenance/on" not in snippet or "try_files on" in snippet
    for name in ("Caddyfile", "Caddyfile.release"):
        text = (root / name).read_text()
        site = text[text.index("{$KINDLY_SITE_ADDRESSES}") :]
        assert site.index("import /etc/caddy/maintenance.caddy") < site.index("handle")
