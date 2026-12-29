"""
Page patterns, levels of actions and the small things of the administration (ADR-0152, AP4, AP5, AP7). All accounts
and values are synthetic.
"""

import re
from pathlib import Path

import pytest
from django.urls import reverse

from accounts.models import AuditEvent
from test_roles import signed_in_admin

pytestmark = pytest.mark.django_db
TEMPLATES = Path(__file__).resolve().parent.parent / "src" / "templates" / "administration"


@pytest.fixture
def owner(make_user, totp_for):
    return signed_in_admin(make_user, totp_for, "owner@example.com", superuser=True)


# --- AP4: lists, details, forms -----------------------------------------------------------------------------------


def test_a_long_list_is_paged_fifty_at_a_time(owner, make_user):
    for n in range(119):  # with the owner: 120 accounts
        make_user(f"synthetic{n:03d}@example.com")
    page = owner.get(reverse("administration:users"))
    assert len(page.context["users"]) == 50 and "1–50 von 120" in page.content.decode()
    third = owner.get(reverse("administration:users") + "?page=3")
    assert len(third.context["users"]) == 20 and "101–120 von 120" in third.content.decode()
    # the filters stay when paging
    found = owner.get(reverse("administration:users") + "?q=synthetic&page=2").content.decode()
    assert "q=synthetic&amp;page=3" in found


LISTS = [
    "users",
    "invitations",
    "professionals",
    "groups",
    "blocks",
    "medical",
    "catalog",
    "knowledge",
    "sources",
    "operations",
    "privacy",
    "feedback",
    "roles",
]


def test_every_list_has_its_main_action_in_the_same_place(owner):
    for name in LISTS:
        page = owner.get(reverse(f"administration:{name}")).content.decode()
        assert 'class="page-actions"' in page, name


TABBED = [
    "users",
    "blocks",
    "catalog",
    "knowledge",
    "privacy",
    "feedback",
    "security_log",
    "audit_log",
    "operations_log",
]


def test_every_filter_bar_marks_exactly_one_tab(owner):
    for name in TABBED:
        page = owner.get(reverse(f"administration:{name}")).content.decode()
        bar = re.search(r'<nav class="filter-row admin-tabs".*?</nav>', page, re.S)
        assert bar, name
        assert bar.group(0).count('aria-current="page"') == 1, name


def test_creating_has_a_page_of_its_own(owner):
    for name, target in [("invitations", "invitation_new"), ("groups", "group_new"), ("system", "deadline_new")]:
        page = owner.get(reverse(f"administration:{name}")).content.decode()
        assert f'href="{reverse(f"administration:{target}")}"' in page, name
        assert (
            f'action="{reverse(f"administration:{target}")}"' not in page
            and '<form method="post" class="invite-link-form">' not in page
        )
        assert owner.get(reverse(f"administration:{target}")).status_code == 200, target


def test_the_catalogue_is_searched_and_paged(owner):
    from health.models import Concept

    total = Concept.objects.count()
    page = owner.get(reverse("administration:catalog"))
    assert len(page.context["rows"]) == min(50, total)
    some = Concept.objects.order_by("code").first()
    found = owner.get(reverse("administration:catalog"), {"q": some.code}).context["rows"]
    assert some.code in [r["concept"].code for r in found]
    domain = next(d for c in Concept.objects.all() for d in c.domains)
    shown = owner.get(reverse("administration:catalog"), {"area": domain}).context["rows"]
    assert shown and all(domain in r["concept"].domains for r in shown)


def test_the_roles_are_a_short_table_and_their_rights_on_their_page(owner):
    from accounts.models import AdminRole

    page = owner.get(reverse("administration:roles")).content.decode()
    role = AdminRole.objects.get(key="support")
    assert reverse("administration:role_edit", args=[role.pk]) in page
    assert "Einen Link für ein neues Passwort senden" not in page  # the rights are on the role's page
    assert (
        "Einen Link für ein neues Passwort senden"
        in owner.get(reverse("administration:role_edit", args=[role.pk])).content.decode()
    )


def test_the_schedule_is_part_of_the_data_sources(owner):
    page = owner.get(reverse("administration:sources")).content.decode()
    assert "Intervall" in page and reverse("administration:schedule") in page
    form = owner.get(reverse("administration:schedule")).context["form"]
    assert set(form.fields) == {"sync_minutes", "analysis_hour"}  # no field per service any more


def test_the_account_page_of_an_administration_account_leaves_out_what_only_persons_have(owner, make_user):
    helper = make_user("helper@example.com", staff=True)
    page = owner.get(reverse("administration:user", args=[helper.pk])).content.decode()
    assert "Ansicht" not in page.split("<h2")[0]
    person = make_user("alice@example.com")
    page = owner.get(reverse("administration:user", args=[person.pk])).content.decode()
    assert "Ansicht" in page.split("<h2")[0]


# --- AP5: three levels of actions -----------------------------------------------------------------------------------

MANY = ["medical_change", "maintenance_change", "source_pause", "block_policy", "block_action", "group_parts"]


def test_actions_on_many_have_buttons_of_their_own_kind_and_no_details_triggers():
    for path in TEMPLATES.rglob("*.html"):
        text = path.read_text(encoding="utf-8")
        for form in re.findall(r"<form\b[^>]*>.*?</form>", text, re.S):
            action = re.search(r'action="\{% url \'administration:([a-z_]+)\'', form)
            if action and action.group(1) in MANY:
                for button in re.findall(r"<button\b[^>]*>", form):
                    assert "class=" in button, (path.name, button)
        for details in re.findall(r"<details\b.*?</details>", text, re.S):
            assert "<form" not in details and "<button" not in details, path.name


def _audit():
    return AuditEvent.objects.count()


def _medical_on(key):
    from core import medical

    return medical.is_on(key)


@pytest.fixture
def allowed(settings):
    from core import medical

    for part in medical.parts().values():
        if part.setting:
            setattr(settings, part.setting, True)
    medical.invalidate()


def test_the_emergency_stop_needs_the_word(owner, allowed):
    from core import medical

    key = next(iter(medical.parts()))
    owner.post(reverse("administration:medical_change"), {"action": "on", "key": key, "confirm_word": "EINSCHALTEN"})
    assert _medical_on(key)
    before = _audit()
    step = owner.post(reverse("administration:medical_change"), {"action": "all_off"})
    assert step.status_code == 200 and "NOT-AUS" in step.content.decode() and _medical_on(key)
    wrong = owner.post(reverse("administration:medical_change"), {"action": "all_off", "confirm_word": "ja"})
    assert wrong.status_code == 200 and _medical_on(key) and _audit() == before
    owner.post(reverse("administration:medical_change"), {"action": "all_off", "confirm_word": "not-aus"})
    medical.invalidate()
    assert not _medical_on(key) and _audit() > before


def test_switching_a_medical_function_on_or_for_everybody_needs_the_word(owner, allowed):
    from core import medical

    key = next(iter(medical.parts()))
    owner.post(reverse("administration:medical_change"), {"action": "all_off", "confirm_word": "NOT-AUS"})
    medical.invalidate()
    step = owner.post(reverse("administration:medical_change"), {"action": "on", "key": key})
    assert step.status_code == 200 and not _medical_on(key)
    before = _audit()
    owner.post(reverse("administration:medical_change"), {"action": "on", "key": key, "confirm_word": "einschalten"})
    medical.invalidate()
    assert _medical_on(key) and _audit() > before


def test_the_maintenance_mode_needs_the_word(owner, settings, tmp_path):
    from notices import maintenance

    settings.KINDLY_MAINTENANCE_DIR = str(tmp_path)
    step = owner.post(reverse("administration:maintenance_change"), {"action": "on", "message": "Synthetic"})
    assert step.status_code == 200 and not maintenance.is_on() and "WARTUNG" in step.content.decode()
    before = _audit()
    owner.post(
        reverse("administration:maintenance_change"),
        {"action": "on", "message": "Synthetic", "confirm_word": "Wartung"},
    )
    try:
        assert maintenance.is_on() and _audit() > before
    finally:
        maintenance.switch_off()


def test_the_approval_rule_and_deactivating_a_block_need_the_word(owner):
    from modules.administration import _name
    from modules.models import CataloguePolicy

    step = owner.post(reverse("administration:block_policy"), {"approval": "on"})
    assert step.status_code == 200 and not CataloguePolicy.get().approval_required
    before = _audit()
    owner.post(reverse("administration:block_policy"), {"approval": "on", "confirm_word": "FREIGABE"})
    assert CataloguePolicy.get().approval_required and _audit() > before
    owner.post(reverse("administration:block_policy"), {"approval": "off", "confirm_word": "FREIGABE"})  # asked
    from core.modules import state

    url = reverse("administration:block_action", args=["module", "glucose", "deactivate"])
    was = state("module", "glucose")
    step = owner.post(url, {})
    assert step.status_code == 200 and state("module", "glucose") == was
    assert str(_name("module", "glucose")) in step.content.decode()


def test_the_medical_functions_of_a_group_need_its_name(owner, allowed):
    from accounts.models import PersonGroup
    from core import medical

    group = PersonGroup.objects.create(name="Synthetic study")
    key = next(iter(medical.parts()))
    url = reverse("administration:group_parts", args=[group.pk])
    step = owner.post(url, {"parts": [key]})
    assert step.status_code == 200 and "Synthetic study" in step.content.decode()
    assert group.pk not in (medical.rows().get(key) or (None, True, []))[2]
    before = _audit()
    owner.post(url, {"parts": [key], "confirm_word": "synthetic study"})
    medical.invalidate()
    assert group.pk in medical.rows()[key][2] and _audit() > before


def test_the_colours_of_the_states():
    """Red only for "act now" (AP5.3)."""
    from core.administration import badge_class, deadline_state

    table = {
        "report:new": "",
        "professional:pending": "badge--soon",
        "identity:unchecked": "badge--soon",
        "account:locked": "",
        "account:active": "badge--ok",
        "maintenance:on": "badge--warn",
        "breach:unreported": "badge--warn",
        "source:paused": "badge--soon",
        "unknown:thing": "",
    }
    assert {k: badge_class(k) for k in table} == table
    assert badge_class(deadline_state(21, 30)) == "badge--soon"
    assert badge_class(deadline_state(5, 30)) == "badge--warn"
    assert badge_class(deadline_state(-1, 30)) == "badge--warn"


def test_a_planned_announcement_is_called_off_not_ended(owner):
    from datetime import timedelta

    from django.utils import timezone

    from notices.models import Announcement

    Announcement.objects.create(title="Synthetic", text="x", starts_at=timezone.now() + timedelta(days=1))
    page = owner.get(reverse("administration:operations")).content.decode()
    assert "Absagen" in page and "Jetzt beenden" not in page


# --- AP7: small things ----------------------------------------------------------------------------------------------


def test_a_report_names_the_page_not_only_its_path(owner, make_user):
    from feedback.models import Feedback

    Feedback.objects.create(user=make_user("alice@example.com"), text="synthetic", path="/values/")
    page = owner.get(reverse("administration:feedback")).content.decode()
    assert 'title="/values/">Meine Daten' in page


def test_my_account_of_an_administration_account_is_not_written_for_persons(owner):
    response = owner.get(reverse("personal_settings"))
    assert not {"picture", "time_zone"} & set(response.context["form"].fields)
    assert "wer Daten von dir bekommt" not in response.content.decode()


def test_the_medical_functions_say_one_thing_about_groups(owner):
    page = owner.get(reverse("administration:medical")).content.decode()
    assert "auf der Seite der jeweiligen Gruppe" not in page and "Für alle" in page


def test_numbers_in_the_catalogue_without_a_needless_decimal(owner):
    from health.models import Concept

    Concept.objects.create(
        code="kindly:synthetic.minutes",
        name_de="Synthetische Minuten",
        name_en="Synthetic minutes",
        unit="min",
        plausible_min=0,
        plausible_max=1440,
        domains=["activity"],
    )
    page = owner.get(reverse("administration:catalog"), {"q": "synthetic.minutes"}).content.decode()
    assert "0 – 1.440" in page and "1440,0" not in page


# --- AP3: one word for one thing ------------------------------------------------------------------------------------

LOCALE = Path(__file__).resolve().parent.parent / "src" / "locale"
ADMIN_SOURCES = re.compile(
    r"templates/administration/|accounts/(administration|system_admin|logs_admin|system|attention|"
    r"admin_nav|roles)\.py|modules/(administration|medical_admin)\.py|notices/administration\.py|"
    r"feedback/administration\.py"
)
# E4: Konto, Passwort, zweiter Faktor, Änderungsverlauf, Version, Rückmeldung, Eigentümer
FORBIDDEN = re.compile(
    r"Kennwort|\bMFA\b|Admin-Kont|Änderungsprotokoll|Änderungshistorie|\bRelease|\bNutzer(?!ung)|"
    r"Superuser|alle Rechte"
)


@pytest.mark.parametrize("catalogue", ["de", "de_Formal"])
def test_the_administration_uses_one_word_for_one_thing(catalogue):
    found = []
    for block in (LOCALE / catalogue / "LC_MESSAGES" / "django.po").read_text(encoding="utf-8").split("\n\n"):
        places = " ".join(line for line in block.splitlines() if line.startswith("#:"))
        if not ADMIN_SOURCES.search(places) or block.lstrip().startswith("#~"):
            continue
        text = "".join(re.findall(r'^(?:msgstr(?:\[\d\])? )?"(.*)"$', block.split("msgstr", 1)[-1], re.M))
        if FORBIDDEN.search(text):
            found.append(text[:80])
    assert found == []
