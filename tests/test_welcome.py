"""
The guided start after signing up and "What's new" on the start page
(ADR-0079). Synthetic accounts only.
"""

import pytest
from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse

from accounts.legal import CONSENT_VERSION
from conftest import PASSWORD, login, start_page

pytestmark = pytest.mark.django_db
User = get_user_model()


def _new_account(email="neu@example.com"):
    # as after signing up and consenting (ADR-0103): not welcomed
    user = User.objects.create_user(email=email, password=PASSWORD, health_consent_version=CONSENT_VERSION)
    EmailAddress.objects.create(user=user, email=email, primary=True, verified=True)
    client = Client()
    login(client, email)
    return user, client


def test_the_guided_start_asks_for_topics_then_sources():
    """DR-03: what concerns the person first, as at most eight cards; then the fitting sources, most common first."""
    user, client = _new_account()
    assert client.get(reverse("home")).url == reverse("welcome")
    page = client.get(reverse("welcome")).content.decode()
    assert "Worum geht es dir?" in page and 'value="sleep"' in page
    assert page.count('class="welcome-topic"') <= 8 and "entry-button" not in page and 'class="tabbar"' not in page
    client.post(reverse("welcome") + "?step=topics", {"package": ["sleep", "stress"]})
    user.refresh_from_db()
    assert {"start", "sleep", "stress"} <= set(user.packages) and user.modules_chosen and user.welcomed
    page = client.get(reverse("welcome") + "?step=sources").content.decode()
    fitting = page.split('class="welcome-more"')[0]
    assert 'value="resmed"' in fitting and 'value="garmin"' in fitting and 'value="clickup"' not in fitting
    assert fitting.index('value="garmin"') < fitting.index('value="resmed"')  # the watch before the sleep device
    client.post(reverse("welcome") + "?step=sources", {"source": ["resmed", "own", "unknown"]})
    page = client.get(reverse("welcome") + "?step=done").content.decode()
    assert reverse("sources:detail", args=["resmed"]) in page and "CPAP-Daten" in page
    assert "Deutschland" not in page  # no reassurances about data protection (ADR-0168)
    response = client.post(reverse("welcome") + "?step=done")
    assert response.url == reverse("home")
    assert client.get(reverse("home")).status_code == 200


def test_the_tension_package_needs_the_note_about_urges():
    user, client = _new_account()
    client.post(reverse("welcome") + "?step=topics", {"package": ["tension"]})
    user.refresh_from_db()
    assert "tension" not in (user.packages or [])
    client.post(reverse("welcome") + "?step=topics", {"package": ["tension"], "consent": "on"})
    user.refresh_from_db()
    assert "tension" in user.packages


def test_later_skips_it_for_good():
    user, client = _new_account()
    client.post(reverse("welcome"), {"action": "later"})
    user.refresh_from_db()
    assert user.welcomed and client.get(reverse("home")).status_code == 200
    assert client.get(reverse("welcome")).url == reverse("home")


def test_whats_new_only_up_to_the_running_version():
    from home.news import NEWS, shown

    versions = [n["version"] for n in shown("v0.2.0")]
    assert "v0.2.0" in versions and "v0.3.0" not in versions
    assert [n["version"] for n in shown("dev")] == [n["version"] for n in NEWS]


def test_whats_new_is_one_line_below_the_widgets_not_a_widget(make_user):
    """Design review 2026-12-08 (DR-02): the page starts with the person; an old "news" widget goes away."""
    from core.rls import subject_context
    from home.models import HomeLayout
    from test_sharing import signed_in

    user = make_user("kim@example.com")
    with subject_context(user.subject_id):
        HomeLayout.objects.create(
            subject_id=user.subject_id,
            widgets=[
                {"id": "w0", "type": "news", "x": 0, "y": 0, "w": 12, "h": 2, "s": {}},
                {"id": "w1", "type": "sources", "x": 0, "y": 2, "w": 6, "h": 3, "s": {}},
            ],
        )
    client = signed_in("kim@example.com")
    page = start_page(client)
    assert '"news": {"version"' in page and '"type": "news"' not in page  # a line of its own, no widget
    with subject_context(user.subject_id):
        assert [(w["type"], w["y"]) for w in HomeLayout.objects.get(subject_id=user.subject_id).widgets] == [
            ("sources", 0)
        ]


def test_the_start_counts_as_done_once_the_packages_are_chosen():
    """UXP-02: whoever leaves the last page for a source in a new tab does not get the start again."""
    _user, client = _new_account("tab@example.com")
    client.post(reverse("welcome") + "?step=topics", {"package": ["sleep"]})
    assert client.get(reverse("welcome") + "?step=sources").status_code == 200
    home = client.get(reverse("home"))
    assert home.status_code == 200 and 'class="main-nav"' in home.content.decode()
    page = client.get(reverse("welcome") + "?step=done").content.decode()
    assert "entry-button" not in page  # the guided start shows no menu (UXP-16)


def test_a_module_brought_by_another_package_is_no_topic_of_its_own():
    """UXP-09."""
    from modules.registry import PACKAGES
    from modules.themes import mine

    on = set(PACKAGES["menopause"].modules)
    assert "fitness" not in [t.key for t in mine(on, {"menopause"})]
    assert "fitness" in [t.key for t in mine(on | {"training"}, {"menopause", "fitness"})]


def test_switching_womens_health_off_in_the_profile_switches_its_packages_off(make_user):
    """FA-03: the topic stayed listed and led to an empty English 404."""
    from modules import service

    user = make_user("w@example.com")
    user.womens_health = True
    user.save()
    service.add_package(user, "menopause")
    user.refresh_from_db()
    assert "menopause" in user.packages
    user.womens_health = False
    user.save(update_fields=["womens_health"])
    user.refresh_from_db()
    assert "menopause" not in user.packages


def test_a_new_account_sees_at_most_six_topics_first():
    """Zielgruppen Z0.1 (MD-01): at most six topics visible, the rest folded under "More topics"."""
    import re

    from modules.registry import FEATURED_MAX, featured

    user, client = _new_account()
    page = client.get(reverse("welcome")).content.decode()
    first = page.split("data-featured", 1)[1].split("</fieldset>", 1)[0]
    assert 0 < len(re.findall(r'name="package"', first)) <= FEATURED_MAX == 6
    assert "data-more-topics" in page and 'value="chronic"' in page.split("data-more-topics", 1)[1]
    assert "start" not in featured() and len(featured("chronic")) <= 6 and "chronic" in featured("chronic")


def test_a_topic_link_switches_on_exactly_that_topic():
    """Zielgruppen Z0.1: /start/<topic>/ switches on that topic; a new account goes on to the sources."""
    user, client = _new_account()
    response = client.get(reverse("start_topic", args=["menopause"]))
    user.refresh_from_db()
    assert set(user.packages) == {"start", "menopause"} and user.welcomed
    assert response.url == reverse("welcome") + "?step=sources"
    assert client.get(reverse("start_topic", args=["nonsense"])).status_code == 404
    assert client.get(reverse("start_topic", args=["save"])).status_code in (404, 405)  # the start page's own urls


def test_a_topic_link_without_an_account_is_kept_through_the_invitation():
    """Without public sign-up the topic link works together with an invitation link (ADR-0073)."""
    from accounts.models import InviteLink
    from modules.welcome import START_KEY

    client = Client()
    response = client.get(reverse("start_topic", args=["sleep"]))
    assert reverse("account_login") in response.url and client.session[START_KEY] == "sleep"
    from datetime import timedelta

    from django.utils import timezone

    link = InviteLink.objects.create(label="Beta", max_uses=3, expires_at=timezone.now() + timedelta(days=7))
    other = Client()
    response = other.get(reverse("start_topic", args=["fitness"]) + f"?invite={link.token}")
    assert response.url == reverse("account_signup") and other.session[START_KEY] == "fitness"
    # or the invitation link itself with the topic
    third = Client()
    third.get(reverse("invite_link", args=[link.token]) + "?topic=menopause")
    assert third.session[START_KEY] == "menopause"
