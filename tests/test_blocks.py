"""Building blocks and themes in the administration (ADR-0143): the contract every block keeps, definitions by
file, installing, switching, withdrawing and deleting, the optional approval by a second account, the rights."""

import json
import re
from pathlib import Path

import pytest
from django.contrib.auth.models import Group
from django.test import Client
from django.urls import reverse
from django.utils import translation

from conftest import PASSWORD, diary_page, login

SPRITE = Path(__file__).resolve().parent.parent / "src/static/icons/sprite.svg"


def admin(make_user, totp_for, email="root@example.com", *, superuser=True, roles=(), fresh=True):
    account = make_user(email, staff=True)
    account.is_superuser = superuser
    account.save()
    account.groups.set(Group.objects.filter(name__in=roles))
    code, _ = totp_for(account)
    client = Client()
    login(client, email)
    client.post(reverse("mfa_authenticate"), {"code": code()})
    if fresh:
        client.post(reverse("account_reauthenticate"), {"password": PASSWORD})
    client.account = account
    return client


def act(client, kind, key, action, confirm=False):
    """confirm: type the name, as the confirmation step asks (ADR-0152, E5)."""
    from modules.administration import _name

    return client.post(
        reverse("administration:block_action", args=[kind, key, action]),
        {"confirm_word": str(_name(kind, key))} if confirm else {},
    )


def state(kind, key):
    from core.modules import state as current
    from modules.catalogue import invalidate

    invalidate()
    return current(kind, key)


# --- The contract (docs/bausteine.md) ---------------------------------------------------------------------


def test_every_building_block_and_theme_keeps_the_contract():
    from core.modules import AREAS, GROUPS, MODULES, PACKAGES
    from modules import registry  # noqa: F401
    from modules.themes import BY_KEY

    icons = set(re.findall(r'id="i-([a-z0-9-]+)"', SPRITE.read_text()))
    for key, m in MODULES.items():
        assert re.fullmatch(r"[a-z][a-z0-9_]{1,30}", key), key
        assert str(m.name) and str(m.description), key
        assert m.area in AREAS, (key, m.area)
        assert m.icon in icons, (key, m.icon)
        assert set(m.requires) <= set(MODULES), (key, m.requires)
        assert m.source in ("code", "definition") and m.version >= 1, key
    for key, p in PACKAGES.items():
        assert set(p.modules) <= set(MODULES), (key, p.modules)
        assert p.icon in icons and (not p.group or p.group in GROUPS), key
        assert p.source == "code" or key in BY_KEY, f"theme {key} by definition has no topic page"


def test_definitions_become_parts_of_the_interfaces():
    """The example files in tests/definitions: an entry block and a theme."""
    from core.modules import MODULES, PACKAGES
    from health.catalog import CATALOG
    from health.manual import ManualSource
    from mind.settings_store import TOPIC_OF_MODULE
    from mind.topics import QUESTIONS, TOPICS
    from modules import registry  # noqa: F401
    from modules.themes import BY_KEY

    block = MODULES["tinnitus"]
    assert block.source == "definition" and block.requires == ("diary",) and block.version == 1
    assert TOPIC_OF_MODULE["tinnitus"] == "tinnitus" and TOPICS["tinnitus"].domain == "body"
    assert QUESTIONS["tinnitus.loudness"].concept == "kindly:def.tinnitus.loudness"
    assert {"kindly:def.tinnitus.loudness", "kindly:def.tinnitus.sleep"} <= {c["code"] for c in CATALOG}
    assert "mind_tinnitus" in ManualSource.data_types
    assert PACKAGES["ears"].modules == ("tinnitus", "diary", "visit") and BY_KEY["ears"].lead == ("tinnitus",)
    for language, text in (("de", "dich"), ("de-formal", "Sie"), ("en", "you")):
        with translation.override(language):
            assert text in str(block.description)


@pytest.mark.parametrize(
    "change,rule",
    [
        (lambda d: d.pop("format"), "format"),
        (lambda d: d.update(key="Bad Key"), "key"),
        (lambda d: d["name"].pop("de-formal"), "text"),
        (lambda d: d["questions"][0].update(kind="text"), "kind"),
        (lambda d: d.update(data_area="lab"), "data_area"),
        (lambda d: d.update(questions=[]), "questions"),
    ],
)
def test_a_broken_definition_stops_with_the_rule_named(tmp_path, change, rule):
    from core.definitions import DefinitionError, load

    data = json.loads((Path(__file__).parent / "definitions/tinnitus.json").read_text())
    change(data)
    (tmp_path / "tinnitus.json").write_text(json.dumps(data))
    with pytest.raises(DefinitionError, match=rule):
        load(str(tmp_path))


# --- States and what they do -------------------------------------------------------------------------------


def test_what_was_shipped_is_installed_and_new_ones_wait(db):
    from core.modules import MODULES, allowed_for, packages_switched_off

    assert all(state("module", k) == "active" for k in MODULES if k != "tinnitus")
    assert state("module", "tinnitus") is None and state("theme", "ears") is None
    assert "tinnitus" not in allowed_for(None, {"tinnitus"}) and "ears" in packages_switched_off()


def test_install_switch_withdraw_and_delete(make_user, totp_for):
    from core.modules import active, allowed_for

    root = admin(make_user, totp_for)
    alice = make_user("alice@example.com", modules=["diary"])
    act(root, "module", "tinnitus", "install")
    act(root, "theme", "ears", "install")
    assert state("module", "tinnitus") == state("theme", "ears") == "active"
    person = Client()
    login(person, "alice@example.com")
    person.post(reverse("modules:index"), {"action": "on", "module": "tinnitus"})  # as a person switches it on
    alice.refresh_from_db()
    assert "tinnitus" in active(alice)
    assert "Wie laut waren die Geräusche heute?" in diary_page(person)  # asked in the look back on the day

    act(root, "theme", "ears", "withdraw", confirm=True)
    act(root, "module", "tinnitus", "withdraw", confirm=True)
    assert "tinnitus" in active(alice) and "tinnitus" not in allowed_for(alice, {"tinnitus"})  # keeps, nobody new
    act(root, "module", "tinnitus", "uninstall", confirm=True)
    assert state("module", "tinnitus") == "withdrawn"  # a theme still brings it
    act(root, "theme", "ears", "uninstall", confirm=True)
    assert state("theme", "ears") is None
    act(root, "module", "tinnitus", "uninstall", confirm=True)
    assert state("module", "tinnitus") == "withdrawn"  # alice still has it on
    act(root, "module", "tinnitus", "deactivate", confirm=True)
    assert "tinnitus" not in active(alice)  # off for everybody, her entries stay
    alice.modules = ["diary"]  # she switched it off herself
    alice.save(update_fields=["modules"])
    act(root, "module", "tinnitus", "uninstall", confirm=True)
    assert state("module", "tinnitus") is None
    page = root.get(reverse("administration:block", args=["module", "tinnitus"])).content.decode()
    for text in ("installiert", "zurückgezogen", "deaktiviert", "aus dem Katalog gelöscht"):
        assert text in page


def test_the_rules_keep_what_others_need(make_user, totp_for):
    root = admin(make_user, totp_for)
    act(root, "module", "meds", "deactivate", confirm=True)
    assert state("module", "meds") == "active"  # headache needs it
    act(root, "module", "meds", "withdraw", confirm=True)
    assert state("module", "meds") == "active"
    act(root, "module", "visit", "uninstall", confirm=True)
    assert state("module", "visit") == "active"  # active: withdraw first
    act(root, "module", "glucose", "deactivate", confirm=True)
    assert state("module", "glucose") == "inactive"
    from core.modules import packages_switched_off

    assert "glucose" in packages_switched_off()  # a theme with an inactive block is not offered
    act(root, "module", "glucose", "activate")
    assert state("module", "glucose") == "active"


def test_the_worker_knows_the_catalogue(make_user):
    """The states are in the data database: the worker, which never reaches the accounts, reads them too."""
    from conftest import db_role
    from core.models import BlockState
    from core.modules import catalogue_off

    BlockState.objects.filter(kind="module", key="glucose").update(state="inactive")
    with db_role("kindly_worker"):
        from modules.catalogue import invalidate

        invalidate()
        assert "glucose" in catalogue_off("module")


# --- Fresh sign-in, rights and the approval -----------------------------------------------------------------


def test_every_change_needs_a_fresh_sign_in(make_user, totp_for):
    import time

    root = admin(make_user, totp_for, fresh=False)
    session = root.session
    for key in list(session.keys()):
        if "authentication_records" in key or key == "account_authentication_methods":
            session[key] = [{**r, "at": time.time() - 600} for r in session[key]]
    session.save()
    response = act(root, "module", "glucose", "deactivate", confirm=True)
    assert response.status_code == 302 and "reauthenticate" in response.url
    assert state("module", "glucose") == "active"


def test_only_the_rights_of_the_role(make_user, totp_for):
    audit = admin(make_user, totp_for, "audit@example.com", superuser=False, roles=["Prüfung"])
    page = audit.get(reverse("administration:block", args=["module", "glucose"]))
    assert page.status_code == 200 and "block_action" not in page.content.decode()
    assert b"/blocks/module/glucose/deactivate/" not in page.content
    assert act(audit, "module", "glucose", "deactivate", confirm=True).status_code == 403
    support = admin(make_user, totp_for, "support@example.com", superuser=False, roles=["Support"])
    assert support.get(reverse("administration:blocks")).status_code == 403
    blocks = admin(make_user, totp_for, "blocks@example.com", superuser=False, roles=["Angebot"])
    act(blocks, "module", "tinnitus", "install")
    assert state("module", "tinnitus") == "active"
    assert blocks.post(reverse("administration:block_policy"), {"approval": "on"}).status_code == 403


def test_the_optional_approval_by_a_second_account(make_user, totp_for):
    from modules.models import BlockRequest, CataloguePolicy

    root = admin(make_user, totp_for)
    blocks = admin(make_user, totp_for, "blocks@example.com", superuser=False, roles=["Angebot"])
    root.post(reverse("administration:block_policy"), {"approval": "on", "confirm_word": "FREIGABE"})
    assert CataloguePolicy.get().approval_required
    act(blocks, "module", "tinnitus", "install")
    assert state("module", "tinnitus") is None
    asked = BlockRequest.objects.get(key="tinnitus", decision="waiting")
    blocks.post(reverse("administration:block_request", args=[asked.pk]), {"decision": "approve"})
    assert state("module", "tinnitus") is None  # not by the one who asked
    root.post(reverse("administration:block_request", args=[asked.pk]), {"decision": "approve"})
    assert state("module", "tinnitus") == "active"
    asked.refresh_from_db()
    assert asked.decision == "approved" and asked.decided_by == root.account

    root.post(reverse("administration:block_policy"), {"approval": "off", "confirm_word": "FREIGABE"})
    assert CataloguePolicy.get().approval_required  # switching off waits for a second account too
    off = BlockRequest.objects.get(kind="policy", decision="waiting")
    root.post(reverse("administration:block_request", args=[off.pk]), {"decision": "approve"})
    assert CataloguePolicy.get().approval_required
    other = admin(make_user, totp_for, "second@example.com")
    other.post(reverse("administration:block_request", args=[off.pk]), {"decision": "approve"})
    assert not CataloguePolicy.get().approval_required


def test_the_overview_lists_everything_shipped(make_user, totp_for):
    root = admin(make_user, totp_for)
    page = root.get(reverse("administration:blocks")).content.decode()
    assert "Ohrgeräusche (Beispiel)" in page and "nicht installiert" in page and "Tagebuch" in page
    detail = root.get(reverse("administration:block", args=["module", "headache"])).content.decode()
    assert "headache:index" in detail and "Medikamente" in detail  # pages and what it needs


def test_reminders_of_a_block_switched_off_rest(make_user):
    """The worker sends reminders; a building block the administration switched off sends none."""
    from django.utils import timezone

    from core.models import BlockState
    from core.rls import ensure_subject, subject_context
    from reminders.models import Reminder
    from reminders.service import occurrences

    alice = make_user("alice@example.com")
    ensure_subject(alice.subject_id)
    today = timezone.localdate()
    with subject_context(alice.subject_id):
        Reminder.objects.create(subject_id=alice.subject_id, kind="checkin", times=["08:00"])
        assert occurrences(alice.subject_id, today)
        BlockState.objects.filter(kind="module", key="diary").update(state="inactive")
        state("module", "diary")  # fresh from the database
        assert occurrences(alice.subject_id, today) == []


# --- ADR-0144: themes and their blocks, presets, medical blocks, the assistant --------------------------------


def test_every_theme_has_an_icon_of_its_own():
    from core.modules import MODULES, PACKAGES
    from modules import registry  # noqa: F401
    from modules.themes import BY_KEY

    icons = [p.icon for p in PACKAGES.values()]
    assert len(icons) == len(set(icons)), sorted(i for i in icons if icons.count(i) > 1)
    assert not set(icons) & {m.icon for m in MODULES.values()}  # a theme's icon never means a block
    assert all(BY_KEY[k].icon == p.icon for k, p in PACKAGES.items() if k in BY_KEY)


def test_a_theme_brings_its_blocks_and_takes_its_own_along(make_user, totp_for):
    root = admin(make_user, totp_for)
    act(root, "theme", "ears", "install")
    assert state("module", "tinnitus") == state("theme", "ears") == "active"
    page = root.get(reverse("administration:block", args=["theme", "ears"])).content.decode()
    assert "Mit Bausteinen löschen" not in page  # active: withdraw first
    act(root, "theme", "ears", "withdraw", confirm=True)
    page = root.get(reverse("administration:block", args=["theme", "ears"])).content.decode()
    along = page.split("Mit Bausteinen löschen")[0].rsplit("action-row", 1)[1]  # the row of that change
    assert "Ohrgeräusche (Beispiel)" in along and "Mitbringbogen" not in along and "Tagebuch" not in along
    act(root, "theme", "ears", "uninstall_with_blocks", confirm=True)
    assert state("theme", "ears") is None and state("module", "tinnitus") is None
    assert state("module", "diary") == state("module", "visit") == "active"  # other themes need them


def test_blocks_people_use_stay_when_their_theme_goes(make_user, totp_for):
    root = admin(make_user, totp_for)
    act(root, "theme", "ears", "install")
    make_user("alice@example.com", modules=["diary", "tinnitus"])
    act(root, "theme", "ears", "withdraw", confirm=True)
    act(root, "theme", "ears", "uninstall_with_blocks", confirm=True)
    assert state("theme", "ears") is None and state("module", "tinnitus") == "active"


def test_a_theme_presets_a_shared_block(make_user):
    """The example theme narrows the example block to its required questions; alone, the block asks all."""
    from core.modules import presets_for
    from core.rls import ensure_subject
    from mind.views import _questions

    assert presets_for({"ears"}, "tinnitus", "questions") == set()
    assert presets_for({"start"}, "tinnitus", "questions") is None  # no chosen theme brings it
    alone = make_user("alone@example.com", modules=["diary", "tinnitus"])
    ensure_subject(alone.subject_id)
    alone.packages = []
    alone.save(update_fields=["packages"])
    themed = make_user("themed@example.com", modules=["diary", "tinnitus"])
    ensure_subject(themed.subject_id)
    themed.packages = ["ears"]
    themed.save(update_fields=["packages"])
    from mind.settings_store import follow_modules

    for person in (alone, themed):
        from core.rls import subject_context

        with subject_context(person.subject_id):
            follow_modules(person.subject_id, {"diary", "tinnitus"})
    from core.rls import subject_context

    keys = {}
    for p in (alone, themed):
        with subject_context(p.subject_id):  # as in the person's request
            keys[p.email] = {q.key for q in _questions(p.subject_id, "day", {"scale", "level", "yesno"})}
    assert "tinnitus.sleep" in keys["alone@example.com"] and "tinnitus.loudness" in keys["alone@example.com"]
    assert "tinnitus.sleep" not in keys["themed@example.com"] and "tinnitus.loudness" in keys["themed@example.com"]


def test_a_medical_block_without_certificate_stays_out_of_production(make_user, totp_for, settings):
    import dataclasses

    from core.modules import MODULES, catalogue_off

    settings.KINDLY_UNCERTIFIED_MEDICAL = False  # as in production
    original = MODULES["tinnitus"]
    MODULES["tinnitus"] = dataclasses.replace(original, medical="candidate")
    try:
        root = admin(make_user, totp_for)
        act(root, "module", "tinnitus", "install")
        assert state("module", "tinnitus") is None
        act(root, "theme", "ears", "install")
        assert state("theme", "ears") is None
        settings.KINDLY_UNCERTIFIED_MEDICAL = True  # development and staging
        act(root, "module", "tinnitus", "install")
        assert state("module", "tinnitus") == "active" and "tinnitus" not in catalogue_off("module")
        settings.KINDLY_UNCERTIFIED_MEDICAL = False
        assert "tinnitus" in catalogue_off("module") and "ears" in catalogue_off("theme")  # active: off anyway
        MODULES["tinnitus"] = dataclasses.replace(original, medical="certified", certificate="IIa, NB 0123, v1")
        assert "tinnitus" not in catalogue_off("module")
    finally:
        MODULES["tinnitus"] = original


def test_the_list_shows_which_themes_use_a_block(make_user, totp_for):
    root = admin(make_user, totp_for)
    page = root.get(reverse("administration:blocks")).content.decode()
    # the report for appointments is in 19 themes (18 and the example), the diary in 10
    assert 'title="Kopfschmerzen"' in page and "nur in diesem Thema" in page and "+13" in page
    assert "von 10 Themen genutzt" in page


def test_the_assistant_is_free_in_advice_and_recommendations():
    from assistant.prompt import CHARACTER

    assert "Free in advice and in recommendations" in CHARACTER
    assert "never tell" not in CHARACTER and "do not prescribe" not in CHARACTER
    assert "112" in CHARACTER  # an emergency is named first


# --- For groups only: a trial before everybody gets it (ADR-0146) -----------------------------------------------


def test_a_new_theme_is_tried_by_a_group_first_and_then_released(make_user, totp_for):
    from accounts import groups as G
    from accounts.models import PersonGroup
    from core.modules import active, allowed_for, offered_packages, packages_switched_off

    root = admin(make_user, totp_for)
    alice, bob = make_user("alice@example.com", modules=["diary"]), make_user("bob@example.com", modules=["diary"])
    testers = PersonGroup.objects.create(name="Synthetic testers")
    G.add(testers, alice)
    # given to the group before it is installed: never visible to everybody for a moment
    response = root.post(
        reverse("administration:block_audience", args=["theme", "ears"]), {"groups": [str(testers.pk)]}
    )
    assert response.status_code == 302
    from core.models import BlockAudience

    assert set(BlockAudience.objects.values_list("kind", "key")) == {("theme", "ears"), ("module", "tinnitus")}
    act(root, "theme", "ears", "install")
    state("theme", "ears")  # fresh cache
    assert "ears" in offered_packages(alice) and "ears" not in offered_packages(bob)
    assert "ears" in packages_switched_off()  # visitors and "for everybody" questions do not see it
    assert allowed_for(alice, {"tinnitus"}) == {"tinnitus"} and not allowed_for(bob, {"tinnitus"})
    for person in (alice, bob):
        person.modules = ["diary", "tinnitus"]
        person.save(update_fields=["modules"])
    assert "tinnitus" in active(alice) and "tinnitus" not in active(bob)
    # the administration's pages say so
    page = root.get(reverse("administration:blocks") + "?state=trial").content.decode()
    assert "Ohren (Beispiel)" in page and "nur Gruppen" in page
    page = root.get(reverse("administration:group", args=[testers.pk])).content.decode()
    assert "Ohren (Beispiel)" in page
    # released for everybody, its own block along
    root.post(reverse("administration:block_audience", args=["theme", "ears"]), {"everyone": "yes"})
    state("theme", "ears")
    assert not BlockAudience.objects.exists()
    assert "ears" in offered_packages(bob) and "tinnitus" in active(bob)


def test_a_trial_needs_a_group_and_the_right(make_user, totp_for):
    from accounts.models import PersonGroup
    from core.models import BlockAudience

    PersonGroup.objects.create(name="Synthetic testers")
    root = admin(make_user, totp_for)
    root.post(reverse("administration:block_audience", args=["module", "tinnitus"]), {})
    assert not BlockAudience.objects.exists()  # no group chosen: nothing changes
    viewer = admin(make_user, totp_for, "view@example.com", superuser=False, roles=["Prüfung"])
    response = viewer.post(
        reverse("administration:block_audience", args=["module", "tinnitus"]),
        {"groups": [str(PersonGroup.objects.get().pk)]},
    )
    assert response.status_code == 403 and not BlockAudience.objects.exists()


def test_the_worker_knows_a_trial_and_reminders_rest_for_others(make_user):
    """Reminders are sent by housekeeping and the worker, which never reach the accounts database."""
    from types import SimpleNamespace

    from accounts import groups as G
    from accounts.models import PersonGroup
    from conftest import db_role
    from core.models import BlockAudience
    from core.modules import catalogue_off

    alice, bob = make_user("alice@example.com"), make_user("bob@example.com")
    testers = PersonGroup.objects.create(name="Synthetic testers")
    G.add(testers, alice)
    BlockAudience.objects.create(kind="module", key="meds", groups=[testers.pk])
    with db_role("kindly_worker"):
        state("module", "meds")
        assert "meds" not in catalogue_off("module", SimpleNamespace(subject_id=alice.subject_id))
        assert "meds" in catalogue_off("module", SimpleNamespace(subject_id=bob.subject_id))


def test_deleting_a_group_takes_it_from_trials(make_user):
    from accounts import groups as G
    from accounts.models import PersonGroup
    from core.models import BlockAudience

    testers = PersonGroup.objects.create(name="Synthetic testers")
    BlockAudience.objects.create(kind="module", key="meds", groups=[testers.pk])
    G.delete(testers)
    assert BlockAudience.objects.get().groups == []  # for nobody now, not suddenly for everybody
