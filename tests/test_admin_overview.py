"""
The overview of the administration as a work list (ADR-0152, AP2): one source for what needs attention, in two
levels, each item with its target; tiles that lead to the list they count. All accounts are synthetic.
"""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from accounts.models import BackupRun, Breach
from accounts.roles import PREDEFINED_ROLES
from test_roles import signed_in_admin

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def worker_alive():
    from conftest import db_role
    from sources.models import WorkerStatus

    with db_role("kindly_worker"):  # the worker reports itself
        WorkerStatus.objects.update_or_create(pk=1, defaults={"seen_at": timezone.now()})


@pytest.fixture(autouse=True)
def room_on_the_disk(settings):
    """How full the disk of the machine is that runs the tests must not add an open point."""
    settings.KINDLY_DISK_WARN_PERCENT = 101


@pytest.fixture
def owner(make_user, totp_for):
    return signed_in_admin(make_user, totp_for, "owner@example.com", superuser=True)


def _items(client):
    response = client.get(reverse("administration:index"))
    return [("now", i) for i in response.context["now"]] + [("soon", i) for i in response.context["soon"]]


def _found(client, entry):
    return [(level, i.url.split("#")[0]) for level, i in _items(client) if i.entry == entry]


def _breach():
    Breach.objects.create(noticed_at=timezone.now() - timedelta(hours=20), what="Synthetic", risk=Breach.Risk.RISK)


def _old_backup(settings):
    settings.KINDLY_BACKUP_MAX_HOURS = 26
    BackupRun.objects.create(ok=True)
    BackupRun.objects.update(at=timezone.now() - timedelta(hours=30))


def _maintenance():
    from notices import maintenance

    maintenance.switch_on("synthetic", by="owner@example.com")


def _paused():
    from sources import pause

    pause.pause("garmin", "synthetic")


def _professional(make_user):
    pro = make_user("pro@example.com", kind="professional")
    pro.review = "pending"
    pro.save()


def _approval(owner_client):
    from modules.models import BlockRequest

    BlockRequest.objects.create(kind="module", key="sleep", action="deactivate")


def _report(make_user):
    from feedback.models import Feedback

    Feedback.objects.create(user=make_user("alice@example.com"), text="synthetic")


CASES = [
    ("breach", "privacy", "now", "administration:privacy"),
    ("backup", "system", "now", "administration:system"),
    ("maintenance", "operations", "now", "administration:operations"),
    ("paused", "sources", "soon", "administration:sources"),
    ("professional", "professionals", "soon", "administration:professionals"),
    ("approval", "blocks", "soon", "administration:blocks"),
    ("report", "feedback", "soon", "administration:feedback"),
]


@pytest.mark.parametrize("case,entry,level,target", CASES)
def test_each_situation_has_its_level_and_target(owner, make_user, settings, case, entry, level, target):
    {
        "breach": _breach,
        "backup": lambda: _old_backup(settings),
        "maintenance": _maintenance,
        "paused": _paused,
        "professional": lambda: _professional(make_user),
        "approval": lambda: _approval(owner),
        "report": lambda: _report(make_user),
    }[case]()
    try:
        assert (level, reverse(target)) in _found(owner, entry), _items(owner)
        assert owner.get(reverse(target)).status_code == 200
    finally:
        if case == "maintenance":
            from notices import maintenance

            maintenance.switch_off()


def test_a_deadline_is_soon_in_its_warning_time_and_now_in_its_last_week(owner):
    from accounts.models import Deadline

    Deadline.objects.create(name="Client-Secret Synthetic", due=timezone.localdate() + timedelta(days=21))
    assert _found(owner, "system") == [("soon", reverse("administration:system"))]
    Deadline.objects.update(due=timezone.localdate() + timedelta(days=5))
    assert _found(owner, "system") == [("now", reverse("administration:system"))]


@pytest.mark.parametrize("role", list(PREDEFINED_ROLES))
def test_a_role_sees_only_what_it_may_open(make_user, totp_for, settings, role):
    _breach()
    _old_backup(settings)
    _paused()
    _professional(make_user)
    _approval(None)
    _report(make_user)
    client = signed_in_admin(make_user, totp_for, f"{role}@example.com", roles=[PREDEFINED_ROLES[role][0]])
    for _level, item in _items(client):
        assert client.get(item.url.split("#")[0]).status_code == 200, (role, item.entry)


def test_every_tile_leads_to_the_list_it_counts(owner, make_user):
    make_user("open@example.com", password=None)  # an open invitation
    locked = make_user("locked@example.com")
    locked.is_active = False
    locked.save()
    make_user("nofactor@example.com")
    _professional(make_user)
    response = owner.get(reverse("administration:index"))
    page = response.content.decode()
    tiles = [("?status=invited", "invited"), ("?status=no_factor", "without_mfa"), ("?status=locked", "locked")]
    for query, key in tiles:
        url = reverse("administration:users") + query
        assert f'<a class="figure" href="{url}">' in page
        listed = owner.get(url).context
        total = listed["page_obj"].paginator.count if listed.get("page_obj") else len(listed["users"])
        assert total == response.context["counts"][key], query
    assert f'<a class="figure" href="{reverse("administration:professionals")}">' in page
    waiting = owner.get(reverse("administration:professionals")).context["waiting"]
    assert len(waiting) == response.context["counts"]["professionals_waiting"] == 1


def test_the_overview_names_the_state_of_the_medical_functions_and_the_sources(owner):
    _paused()
    page = owner.get(reverse("administration:index")).content.decode()
    assert "Medizinische Funktionen" in page and "1 angehalten" in page
    assert "<h1>Übersicht</h1>" in page


def test_an_account_without_rights_is_told_what_it_sees(make_user, totp_for):
    client = signed_in_admin(make_user, totp_for, "none@example.com")
    page = client.get(reverse("administration:index")).content.decode()
    assert "Bis dahin siehst du nur die Übersicht und den Zustand des Systems." in page
