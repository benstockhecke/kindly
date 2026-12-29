"""
The navigation of the administration (ADR-0152, AP1) and asking for the password only where something is done
(AP6). All accounts are synthetic.
"""

import re

import pytest
from django.test import Client
from django.urls import reverse

from accounts.admin_nav import AREAS, ENTRIES, ROW_AT_MOST, url_of
from accounts.models import InviteLink
from accounts.roles import PREDEFINED_ROLES
from conftest import login
from test_roles import signed_in_admin

pytestmark = pytest.mark.django_db


def test_every_page_of_the_administration_belongs_to_exactly_one_entry():
    """A new page without an entry fails here: the menu does not grow again without a plan (VUI-01)."""
    from config.urls import _administration_pages

    names = {p.name for p in _administration_pages()}
    claimed = [n for e in ENTRIES.values() for n in (e.url, *e.pages) if ":" not in n]
    assert not {n for n in claimed if claimed.count(n) > 1}, "a page in two entries"
    assert names - set(claimed) == set(), "give the page an entry in accounts/admin_nav.py"
    assert set(claimed) - names == set(), "an entry names a page that does not exist"


def _shown(response) -> list[str]:
    return [e["key"] for a in response.context["admin_nav"]["areas"] for e in a["entries"]]


ACCOUNTS = [*PREDEFINED_ROLES, "owner", "none"]


def _signed_in(make_user, totp_for, who):
    if who == "owner":
        return signed_in_admin(make_user, totp_for, "owner@example.com", superuser=True)
    roles = [] if who == "none" else [PREDEFINED_ROLES[who][0]]
    return signed_in_admin(make_user, totp_for, f"{who}@example.com", roles=roles)


@pytest.mark.parametrize("who", ACCOUNTS)
def test_the_menu_shows_exactly_the_pages_the_account_can_open(make_user, totp_for, who):
    client = _signed_in(make_user, totp_for, who)
    shown = _shown(client.get(reverse("administration:index")))
    for key, entry in ENTRIES.items():
        status = client.get(url_of(entry)).status_code
        assert (status == 200) == (key in shown), (who, key, status)


@pytest.mark.parametrize("who", ["owner", "admin", "audit", "support"])
def test_every_page_of_the_first_level_marks_itself_and_is_headed_with_its_menu_word(make_user, totp_for, who):
    client = _signed_in(make_user, totp_for, who)
    for key in _shown(client.get(reverse("administration:index"))):
        entry = ENTRIES[key]
        if ":" in entry.url:
            continue  # Django's admin has its own pages
        response = client.get(url_of(entry))
        page = response.content.decode()
        nav = page[page.index('id="admin-nav"') : page.index("</nav>", page.index('id="admin-nav"'))]
        assert nav.count('aria-current="page"') == 1, key
        assert re.search(r'aria-current="page"[^>]*>' + re.escape(str(entry.label)), nav), key
        heading = re.search(r"<h1>(.*?)</h1>", page, re.S).group(1).strip()
        assert heading == str(entry.label), (key, heading)
        assert f"<title>{entry.label} ·" in page, key
        assert not response.context["admin_nav"]["crumbs"], key  # the first level has no breadcrumbs


def test_pages_below_an_entry_mark_it_and_show_where_they_are(make_user, totp_for):
    client = _signed_in(make_user, totp_for, "owner")
    alice = make_user("alice@example.com")
    response = client.get(reverse("administration:user", args=[alice.pk]))
    nav = response.context["admin_nav"]
    assert nav["here"].key == "users"
    assert [c["label"] for c in nav["crumbs"]] == ["Konten"]  # area and entry have the same word: once
    response = client.get(reverse("administration:security_log"))
    assert [(str(c["label"]), bool(c["url"])) for c in response.context["admin_nav"]["crumbs"]] == [
        ("Sicherheit und Datenschutz", False),
        ("Protokolle", True),
    ]
    page = response.content.decode()
    assert 'class="crumbs"' in page and "back-link" not in page and "←" not in page


def test_an_area_with_one_entry_has_no_heading_and_small_accounts_get_a_row(make_user, totp_for):
    client = _signed_in(make_user, totp_for, "reports")  # Rückmeldungen: overview, system, reports
    nav = client.get(reverse("administration:index")).context["admin_nav"]
    assert len(_shown(client.get(reverse("administration:index")))) <= ROW_AT_MOST and nav["row"]
    reports = next(a for a in nav["areas"] if a["key"] == "reports")
    assert reports["label"] == "" and len(reports["entries"]) == 1
    page = client.get(reverse("administration:index")).content.decode()
    assert "data-admin-menu" not in page and "admin-nav--row" in page
    owner = _signed_in(make_user, totp_for, "owner")
    page = owner.get(reverse("administration:index")).content.decode()
    assert "data-admin-menu" in page and "js/admin.js" in page


def test_the_menu_counts_open_points_never_an_exclamation_mark(make_user, totp_for):
    from feedback.models import Feedback

    client = _signed_in(make_user, totp_for, "owner")
    person = make_user("alice@example.com")
    for text in ["one", "two"]:
        Feedback.objects.create(user=person, text=text)
    nav = client.get(reverse("administration:index")).context["admin_nav"]
    feedback = next(e for a in nav["areas"] for e in a["entries"] if e["key"] == "feedback")
    assert feedback["count"] == 2
    from notices import maintenance

    maintenance.switch_on("synthetic", by="owner@example.com")
    try:
        page = client.get(reverse("administration:index")).content.decode()
        operations = next(
            e
            for a in client.get(reverse("administration:index")).context["admin_nav"]["areas"]
            for e in a["entries"]
            if e["key"] == "operations"
        )
        assert operations["count"] == 1 and 'due-dot">!' not in page
    finally:
        maintenance.switch_off()


def test_the_areas_are_those_decided():
    """E1: seven areas cut by task."""
    assert [str(a.label) for a in AREAS] == [
        "",
        "Konten",
        "Angebot",
        "Betrieb",
        "Sicherheit und Datenschutz",
        "Rückmeldungen und Nutzung",
        "Eigentümer",
    ]


# --- AP6: the password is asked for only where something is done -------------------------------------------------


def _fresh(make_user, totp_for):
    """Signed in with password and second factor, nothing else."""
    account = make_user("fresh@example.com", staff=True)
    account.is_superuser = True
    account.save()
    code, _ = totp_for(account)
    client = Client()
    login(client, "fresh@example.com")
    client.post(reverse("mfa_authenticate"), {"code": code()})
    return client


def test_looking_needs_no_fresh_password_right_after_signing_in(make_user, totp_for):
    client = _fresh(make_user, totp_for)
    assert client.get(reverse("administration:security")).status_code == 200
    assert client.get(reverse("administration:invitations")).status_code == 200


def test_doing_still_asks_for_the_password(make_user, totp_for):
    client = _fresh(make_user, totp_for)
    for name in ["administration:security", "administration:invitation_new"]:
        response = client.post(reverse(name), {})
        assert response.status_code == 302 and response.url.startswith(reverse("account_reauthenticate")), name
    link = InviteLink.objects.create(label="Synthetic", max_uses=2, expires_at="2099-01-01T00:00:00Z")
    response = client.post(reverse("administration:invitation_link", args=[link.pk]))
    assert response.url.startswith(reverse("account_reauthenticate"))


def test_the_invitation_list_shows_no_link_but_a_button(make_user, totp_for):
    client = _signed_in(make_user, totp_for, "owner")
    link = InviteLink.objects.create(label="Synthetic", max_uses=2, expires_at="2099-01-01T00:00:00Z")
    for page in [
        client.get(reverse("administration:invitations")).content.decode(),
        client.get(reverse("administration:invitation", args=[link.pk])).content.decode(),
    ]:
        assert link.token not in page
        assert reverse("administration:invitation_link", args=[link.pk]) in page
    shown = client.post(reverse("administration:invitation_link", args=[link.pk]))
    assert shown.status_code == 200 and link.token in shown.content.decode()
