"""The medical functions (ADR-0145): one central switch for "only a wellness product", each part on its own, for
everybody or for groups of people; the server's switch is the upper limit."""

import pytest
from django.contrib.auth.models import Group
from django.test import Client
from django.urls import reverse

from conftest import PASSWORD, login


@pytest.fixture
def root(make_user, totp_for):
    account = make_user("root@example.com", staff=True)
    account.is_superuser = True
    account.save()
    code, _ = totp_for(account)
    client = Client()
    login(client, "root@example.com")
    client.post(reverse("mfa_authenticate"), {"code": code()})
    client.post(reverse("account_reauthenticate"), {"password": PASSWORD})
    client.account = account
    return client


@pytest.fixture(autouse=True)
def _all_allowed_by_the_server(settings):
    for name in (
        "KINDLY_ASSISTANT_CLINICAL_AREAS",
        "KINDLY_MIND_EARLY_HINTS",
        "KINDLY_PRO_ALERTS",
        "KINDLY_HEADACHE_TRIGGER_HINTS",
        "KINDLY_MED_EFFECT_VIEWS",
        "KINDLY_PACING_HINTS",
        "KINDLY_TRAINING_ADAPT",
        "KINDLY_RECOVERY",
        "KINDLY_GLUCOSE",
    ):
        setattr(settings, name, True)


WORDS = {"all_off": "NOT-AUS", "on": "EINSCHALTEN"}  # the typed words of the confirmation step (ADR-0152, E5)


def change(client, **data):
    word = (
        "FÜR ALLE"
        if data.get("action") == "audience" and data.get("everyone") == "yes"
        else WORDS.get(data.get("action"))
    )
    if word and "confirm_word" not in data:
        data["confirm_word"] = word
    return client.post(reverse("administration:medical_change"), data)


def fresh():
    from core import medical

    medical.invalidate()
    return medical


def test_without_a_decision_each_part_follows_the_server(db, settings):
    medical = fresh()
    assert medical.is_on("glucose") and medical.allowed("assistant_advice")
    settings.KINDLY_GLUCOSE = False
    assert not medical.is_on("glucose")
    assert not medical.server_allows("glucose") and medical.server_allows("assistant_advice")


def test_central_off_turns_everything_off_and_one_back_on_alone(root, make_user):
    from core.modules import allowed_for, switched_off

    alice = make_user("alice@example.com")
    change(root, action="all_off")
    medical = fresh()
    assert medical.central()[0] == 0
    assert not any(medical.allowed(k, alice.subject_id) for k in medical.parts())
    assert {"early", "glucose", "recovery"} <= switched_off() and "glucose" not in allowed_for(alice, {"glucose"})
    from assistant.data import CLINICAL_AREAS, allowed_areas

    assert not allowed_areas(CLINICAL_AREAS, alice.subject_id)
    change(root, action="on", key="glucose")
    medical = fresh()
    on, total = medical.central()
    assert on == 1 and total > 1  # the central switch is "on" again, the others stay off
    assert medical.allowed("glucose", alice.subject_id) and not medical.allowed("pacing", alice.subject_id)
    page = root.get(reverse("administration:medical")).content.decode()
    assert "1 von" in page and "Not-Aus" in page


def test_what_the_server_does_not_allow_stays_off(root, settings):
    settings.KINDLY_TRAINING_ADAPT = False
    change(root, action="all_off")
    change(root, action="on", key="training_adapt")
    assert not fresh().is_on("training_adapt")
    assert change(root, action="all_on").status_code == 404  # an emergency stop has no "all on"


def test_functions_are_managed_by_group(root, make_user):
    """Ben: „Ansonsten verwalte ich die medizinischen Funktionen nach Zugehörigkeit zu einer Gruppe eines Nutzers.“"""
    from accounts import groups as G
    from accounts.models import PersonGroup

    alice, bob = make_user("alice@example.com"), make_user("bob@example.com")
    me = PersonGroup.objects.create(name="Only me")
    G.add(me, alice)
    url = reverse("administration:group_parts", args=[me.pk])
    root.post(url, {"parts": ["assistant_advice", "glucose"], "confirm_word": "Only me"})
    medical = fresh()
    assert medical.allowed("assistant_advice", alice.subject_id) and medical.allowed("glucose", alice.subject_id)
    assert not medical.allowed("assistant_advice", bob.subject_id)  # from now on only for its groups
    assert medical.allowed("pacing", bob.subject_id)  # untouched: as before, for everybody
    page = root.get(reverse("administration:group", args=[me.pk])).content.decode()
    assert 'value="glucose" id="part-' in page and "checked" in page
    root.post(url, {"parts": ["glucose"], "confirm_word": "Only me"})
    medical = fresh()
    assert not medical.allowed("assistant_advice", alice.subject_id)  # given to no group any more: nobody
    assert "niemand" in root.get(reverse("administration:medical")).content.decode()


def test_a_part_for_a_group_only(root, make_user):
    from accounts import groups as G
    from accounts.models import PersonGroup
    from assistant.prompt import character
    from core.modules import active

    alice, bob = make_user("alice@example.com"), make_user("bob@example.com")
    study = PersonGroup.objects.create(name="Synthetic study")
    G.add(study, alice)
    change(root, action="audience", key="assistant_advice", groups=[str(study.pk)])
    change(root, action="audience", key="glucose", groups=[str(study.pk)])
    medical = fresh()
    assert medical.allowed("assistant_advice", alice.subject_id) and not medical.allowed(
        "assistant_advice", bob.subject_id
    )
    assert "Free in advice and in recommendations" in character(alice.subject_id)
    assert "Free in advice" not in character(bob.subject_id) and "do not assess" in character(bob.subject_id)
    for person in (alice, bob):
        person.modules = ["diary", "glucose"]
        person.save(update_fields=["modules"])
    assert "glucose" in active(alice) and "glucose" not in active(bob)
    assert not medical.allowed("assistant_advice")  # not for everybody
    G.remove(study, alice)
    assert not fresh().allowed("assistant_advice", alice.subject_id)


def test_the_worker_knows_the_groups(make_user):
    """The assistant runs in the worker, which never reaches the accounts database."""
    from accounts import groups as G
    from accounts.models import PersonGroup
    from conftest import db_role
    from core.models import MedicalPart

    alice = make_user("alice@example.com")
    study = PersonGroup.objects.create(name="Synthetic study")
    G.add(study, alice)
    MedicalPart.objects.create(key="assistant_advice", on=True, everyone=False, groups=[study.pk])
    with db_role("kindly_worker"):
        medical = fresh()
        assert medical.allowed("assistant_advice", alice.subject_id)


def test_administration_accounts_are_never_in_a_group(make_user):
    from django.db import IntegrityError, transaction

    from accounts import groups as G
    from accounts.models import PersonGroup

    admin = make_user("admin@example.com", staff=True)
    study = PersonGroup.objects.create(name="Synthetic study")
    with pytest.raises(G.NotAMember):
        G.add(study, admin)
    with pytest.raises(IntegrityError), transaction.atomic():
        study.members.add(admin)


def test_questionnaire_bands_are_a_part(root, make_user):
    from core.rls import ensure_subject, subject_context
    from questionnaires import service as Q

    alice = make_user("alice@example.com")
    ensure_subject(alice.subject_id)
    with subject_context(alice.subject_id):
        Q.submit(alice.subject_id, "phq9", {str(k): 2 for k in range(1, 10)})
        fresh()
        assert Q.history(alice.subject_id, "phq9")[0]["band"]  # e.g. "moderate"
    change(root, action="off", key="questionnaire_bands")
    fresh()
    with subject_context(alice.subject_id):
        rows = Q.history(alice.subject_id, "phq9")
    assert rows and all(r["band"] == "" for r in rows) and rows[0]["score"] == 18


def test_only_all_permissions_switch_and_groups_need_their_rights(make_user, totp_for):
    audit = make_user("audit@example.com", staff=True)
    audit.groups.set(Group.objects.filter(name="Prüfung"))
    code, _ = totp_for(audit)
    client = Client()
    login(client, "audit@example.com")
    client.post(reverse("mfa_authenticate"), {"code": code()})
    client.post(reverse("account_reauthenticate"), {"password": PASSWORD})
    assert client.get(reverse("administration:medical")).status_code == 200
    assert change(client, action="all_off").status_code == 403
    assert client.get(reverse("administration:groups")).status_code == 200
    assert client.post(reverse("administration:groups"), {"name": "X"}).status_code == 403


def test_groups_in_the_administration(root, make_user):
    from accounts.models import PersonGroup
    from core.models import GroupMembership
    from core.rls import subject_context

    alice = make_user("alice@example.com")
    root.post(reverse("administration:groups"), {"name": "Synthetic study", "description": "for the test"})
    study = PersonGroup.objects.get(name="Synthetic study")
    root.post(reverse("administration:group", args=[study.pk]), {"action": "add", "email": "alice@example.com"})
    root.post(reverse("administration:group", args=[study.pk]), {"action": "add", "email": "root@example.com"})
    assert list(study.members.all()) == [alice]  # never an administration account
    with subject_context(alice.subject_id):
        assert GroupMembership.objects.filter(subject_id=alice.subject_id, group_id=study.pk).exists()
    change(root, action="audience", key="pacing", groups=[str(study.pk)])
    root.post(reverse("administration:group", args=[study.pk]), {"action": "delete", "confirm": "yes"})
    from core.models import MedicalPart

    assert not PersonGroup.objects.exists() and MedicalPart.objects.get(key="pacing").groups == []
    with subject_context(alice.subject_id):
        assert not GroupMembership.objects.filter(subject_id=alice.subject_id).exists()


def test_the_person_never_sees_their_groups(make_user, client):
    """Ben: "Die Nutzer sollen beim Export die Gruppen nicht mit exportieren können. Optimalerweise sieht der
    Nutzer nie, in welcher Gruppe er ist. Die Gruppen dienen rein der Verwaltung." """
    import json

    from accounts import groups as G
    from accounts.data import export_user_data
    from accounts.models import PersonGroup

    alice = make_user("alice@example.com")
    G.add(PersonGroup.objects.create(name="Synthetic secret group", description="only for the administration"), alice)
    exported = json.dumps(export_user_data(alice), default=str)
    assert "Synthetic secret group" not in exported and "only for the administration" not in exported
    login(client, "alice@example.com")
    for name in ("home", "personal_settings", "modules:index"):
        assert "Synthetic secret group" not in client.get(reverse(name), follow=True).content.decode()


def test_the_administration_can_set_a_server_switch(root, settings):
    """ADR-0145: a server switch is set in the administration too:
    allowed (with the typed word), forbidden, or back to the environment's word."""
    settings.KINDLY_ASSISTANT_CLINICAL_AREAS = False
    medical = fresh()
    key = "assistant_clinical"
    assert not medical.server_allows(key)
    page = root.get(reverse("administration:medical")).content.decode()
    assert "KINDLY_ASSISTANT_CLINICAL_AREAS" in page and 'value="server_allow"' in page

    step = root.post(
        reverse("administration:medical_change"),
        {"action": "server_allow", "setting": "KINDLY_ASSISTANT_CLINICAL_AREAS"},
    )
    assert step.status_code == 200 and not fresh().server_allows(key)  # first the word
    root.post(
        reverse("administration:medical_change"),
        {"action": "server_allow", "setting": "KINDLY_ASSISTANT_CLINICAL_AREAS", "confirm_word": "ERLAUBEN"},
    )
    medical = fresh()
    assert medical.server_allows(key) and medical.is_on(key)  # without a decision of its own: on
    assert key not in [k for k in medical.parts() if k.startswith(medical.SERVER)]

    settings.KINDLY_GLUCOSE = True
    root.post(reverse("administration:medical_change"), {"action": "server_forbid", "setting": "KINDLY_GLUCOSE"})
    assert not fresh().server_allows("glucose")
    root.post(reverse("administration:medical_change"), {"action": "server_environment", "setting": "KINDLY_GLUCOSE"})
    assert fresh().server_allows("glucose")

    unknown = root.post(reverse("administration:medical_change"), {"action": "server_allow", "setting": "SECRET_KEY"})
    assert unknown.status_code == 404
    from django.contrib.admin.models import LogEntry

    assert LogEntry.objects.filter(change_message="server allowed").exists()


def test_an_installation_can_start_with_a_part_off_until_the_administration_allows_it(db, settings):
    """ADR-0193: a fresh public installation does not advise on treatment by itself (KINDLY_MEDICAL_START_OFF).
    The administration's word counts as everywhere else; other parts are untouched."""
    from core.models import MedicalPart

    medical = fresh()
    assert medical.is_on("assistant_advice") and medical.is_on("questionnaire_bands")
    settings.KINDLY_MEDICAL_START_OFF = frozenset({"assistant_advice"})
    medical = fresh()
    assert not medical.is_on("assistant_advice") and not medical.allowed("assistant_advice")
    assert medical.is_on("questionnaire_bands")
    MedicalPart.objects.create(key="assistant_advice", on=True, everyone=True, groups=[])
    medical = fresh()
    assert medical.is_on("assistant_advice") and medical.allowed("assistant_advice")


AHI = "kindly:cpap.ahi"


def test_the_ahi_is_rated_only_with_its_part(make_user):
    """ADR-0193: against the usual range, and "counts as well treated", only where the administration allows it;
    the value itself always. Sleep and pulse are untouched."""
    from datetime import date, timedelta
    from types import SimpleNamespace

    from core.models import MedicalPart
    from health.about import about
    from health.assess import RESTING, assess, rated

    alice = make_user("alice@example.com")
    today = date(2026, 12, 5)
    concept = SimpleNamespace(code=AHI, unit="/h", decimals=1, domains=["sleep"], name="AHI")
    days = {today - timedelta(days=i): (9.0 if i == 0 else 2.0 + i % 3, "resmed") for i in range(40)}
    normal = {"day": today.isoformat(), "value": 9.0, "low": 2.0, "high": 4.0, "state": "above"}
    fresh()
    found = assess(concept, days, normal, today, rated(AHI, alice.subject_id))
    assert found["state"] == "above" and "gut behandelt" in about(AHI, alice.subject_id)

    MedicalPart.objects.create(key="cpap_rating", on=False, everyone=True, groups=[])
    fresh()
    assert not rated(AHI, alice.subject_id) and not rated(f"obs:{AHI}") and rated(RESTING, alice.subject_id)
    found = assess(concept, days, normal, today, rated(AHI, alice.subject_id))
    assert found["value"].startswith("9") and found["state"] is None and found["band"] is None
    assert found["words"] == "" and found["tone"] == "neutral"
    assert "gut behandelt" not in about(AHI, alice.subject_id) and "pro Stunde" in about(AHI, alice.subject_id)


def test_a_stored_range_of_the_ahi_is_not_shown_without_its_part(make_user):
    """A result computed while the part was on says nothing about the AHI any more, also not together with others."""
    from types import SimpleNamespace

    from analysis.data import feature_catalogue
    from analysis.present import normal_status
    from core.models import MedicalPart

    alice = make_user("alice@example.com")
    pulse, ahi = "obs:loinc:40443-4", f"obs:{AHI}"
    latest = {"day": "2026-12-05", "value": 9.0, "low": 2.0, "high": 4.0, "state": "above", "lasting": True}
    run = SimpleNamespace(
        subject_id=alice.subject_id,
        result={
            "values": [{"code": c, "worse": "above", "latest": latest, "days": []} for c in (pulse, ahi)],
            "fresh": [pulse, ahi],
            "together": [pulse, ahi],
        },
    )
    fresh()
    shown = normal_status(run, feature_catalogue())
    assert [i["code"] for i in shown["items"]] == [pulse, ahi] and shown["together"]
    MedicalPart.objects.create(key="cpap_rating", on=False, everyone=True, groups=[])
    fresh()
    shown = normal_status(run, feature_catalogue())
    assert [i["code"] for i in shown["items"]] == [pulse] and shown["together"] is None


def test_the_threshold_of_the_blood_pressure_is_a_part(make_user):
    from core.models import MedicalPart
    from core.rls import ensure_subject, subject_context
    from selfcare.views import pressure_data

    alice = make_user("alice@example.com")
    ensure_subject(alice.subject_id)
    fresh()
    with subject_context(alice.subject_id):
        assert pressure_data(alice)["threshold"] is True
        MedicalPart.objects.create(key="pressure_threshold", on=False, everyone=True, groups=[])
        fresh()
        assert pressure_data(alice)["threshold"] is False
