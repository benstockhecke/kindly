"""
Modules and packages (ADR-0058): a small start, packages, pages of
switched-off modules, shared areas paused for the other side, a package
recommended by a professional. All values synthetic.
"""

import pytest
from django.urls import reverse

from conftest import modules_page, start_page
from core.rls import subject_context
from sharing.models import Share
from test_sharing import signed_in

pytestmark = pytest.mark.django_db


@pytest.fixture
def alice(make_user):
    return make_user("alice@example.com", modules=None)  # a new account: nothing chosen yet


@pytest.fixture
def client(alice):
    return signed_in("alice@example.com")


def test_a_new_account_starts_small_and_adds_packages(client, alice):
    from modules.service import active

    assert active(alice) == {"diary", "visit", "emergency", "analysis"}  # analyses for everyone (request, 2026-12-12
    assert '"kind": "modules"' in start_page(client)
    assert client.get(reverse("meds:index")).url.startswith(reverse("modules:index"))  # switched off
    client.post(reverse("modules:index"), {"action": "package", "package": "depression"})
    alice.refresh_from_db()
    assert {"activities", "questionnaires", "early", "crisis", "plan"} <= set(alice.modules) and alice.modules_chosen
    assert "analysis" in alice.modules  # kept on by the first choice
    from mind import settings_store

    with subject_context(alice.subject_id):
        assert settings_store.get(alice.subject_id).topics == ["activation"]  # the diary topic follows
    assert client.get(reverse("careplan:index")).status_code == 200


def test_skills_need_the_consent(client, alice):
    client.post(reverse("modules:index"), {"action": "package", "package": "tension"})
    alice.refresh_from_db()
    assert "skills" not in alice.modules
    client.post(reverse("modules:index"), {"action": "package", "package": "tension", "consent": "on"})
    alice.refresh_from_db()
    assert "skills" in alice.modules


def test_switching_off_pauses_shared_areas(make_user):
    from conftest import db_role

    alice = make_user("alice@example.com")
    doc = make_user("doc@example.com", kind="professional")
    doc.review, doc.first_name = "approved", "Dr. Synthetic"
    doc.save()
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        share = Share.objects.create(
            subject_id=alice.subject_id,
            grantee_id=doc.subject_id,
            grantee_hmac="0" * 64,
            label="Synthetic",
            role="doctor",
            domains=["medication", "sleep"],
            consent_version="share-consent/1",
        )
    client = signed_in("alice@example.com")
    modules = [m for m in alice.modules if m != "meds"]
    client.post(reverse("modules:index"), {"action": "save", "module": modules})
    with subject_context(alice.subject_id):
        share.refresh_from_db()
    assert share.domains == ["sleep"] and share.paused_domains == ["medication"]
    page = signed_in("doc@example.com").get(reverse("care:person", args=[share.pk])).content.decode()
    assert "ausgeschaltet" in page and "Medikamente und Nahrungsergänzung (Plan" in page
    client.post(reverse("modules:index"), {"action": "save", "module": [*modules, "meds"]})
    with subject_context(alice.subject_id):
        share.refresh_from_db()
    assert sorted(share.domains) == ["medication", "sleep"] and share.paused_domains == []


def test_a_professional_recommends_a_package(make_user):
    from conftest import db_role

    alice = make_user("alice@example.com", modules=["diary"])
    doc = make_user("doc@example.com", kind="professional")
    doc.review, doc.first_name = "approved", "Dr. Synthetic"
    doc.save()
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        share = Share.objects.create(
            subject_id=alice.subject_id,
            grantee_id=doc.subject_id,
            grantee_hmac="0" * 64,
            label="Synthetic",
            role="therapist",
            domains=["mind"],
            items=["suggest_plan"],
            consent_version="share-consent/1",
        )
    doc_client = signed_in("doc@example.com")
    assert (
        "Niedergeschlagenheit" in doc_client.get(reverse("care:packages")).content.decode()
        or doc_client.get(reverse("care:packages")).status_code == 200
    )
    doc_client.post(
        reverse("care:suggest_task", args=[share.pk]),
        {"action": "add", "kind": "package", "title": "package", "package": "pain"},
    )
    client = signed_in("alice@example.com")
    assert [r["key"] for r in modules_page(client)["recommended"]] == ["pain"]
    client.post(reverse("modules:index"), {"action": "package", "package": "pain"})
    alice.refresh_from_db()
    assert {"pain", "meds", "visit"} <= set(alice.modules)
    from careplan.models import Task

    with subject_context(alice.subject_id):
        assert Task.objects.get(kind="package").status == "ended"


def test_building_blocks_that_covered_two_subjects_are_split():
    """request, 2026-12-05: each building block stands for one thing; whoever had
    one of the old ones keeps both halves."""
    import importlib

    from modules.registry import MODULES

    for key in ("cpap", "emergency", "postpartum", "mindfulness", "fertility"):
        assert key in MODULES
    assert all(" and " not in str(m.name) and " und " not in str(m.name) for m in MODULES.values())
    split = importlib.import_module("accounts.migrations.0018_split_modules").SPLIT
    assert split["sleep"] == ["cpap"] and split["visit"] == ["emergency"]


def test_packages_keep_their_blocks_and_blocks_switch_alone(make_user):
    """request, 2026-12-05: switching a package off switches off only blocks used
    nowhere else; a package on means all its blocks on, unless one was
    switched off on purpose; each block of a package can be tapped on or off."""
    from accounts.models import User
    from modules.service import active, packages_on

    make_user("bea@example.com", modules=["diary", "visit", "emergency"])
    client = signed_in("bea@example.com")
    for key in ("start", "pain", "sleepcare"):
        client.post(reverse("modules:index"), {"action": "package", "package": key})
    bea = User.objects.get(email="bea@example.com")
    assert packages_on(bea) == {"start", "pain", "sleepcare"}
    client.post(reverse("modules:index"), {"action": "toggle", "module": "meds", "package": "pain"})
    bea.refresh_from_db()
    assert "meds" not in active(bea) and "pain" in packages_on(bea)  # switched off on purpose, package stays
    client.post(reverse("modules:index"), {"action": "package_off", "package": "pain"})
    bea.refresh_from_db()
    assert "pain" not in active(bea) and {"diary", "visit"} <= active(bea)  # held by "start"
    client.post(reverse("modules:index"), {"action": "toggle", "module": "cycle", "package": ""})
    client.post(reverse("modules:index"), {"action": "toggle", "module": "fertility", "package": ""})
    client.post(reverse("modules:index"), {"action": "toggle", "module": "cycle", "package": ""})
    bea.refresh_from_db()
    assert not {"cycle", "fertility"} & active(bea)  # what needs the cycle goes with it
    client.post(reverse("modules:index"), {"action": "package", "package": "pain"})
    bea.refresh_from_db()
    assert {"pain", "meds"} <= active(bea)  # a package on: all its blocks on
    shown = modules_page(client)
    page = shown["text"]
    assert shown["groups"] and any(m["on"] for g in shown["groups"] for p in g["packages"] for m in p["modules"])
    more = page.split('class="tabbar-more-body"')[1].split("</details>")[0]
    # ADR-0167: places under "More", the setting-up in the settings, whose bar this page of the app shows too
    assert reverse("documents:index") in more and reverse("people") in more and reverse("personal_settings") in more
    bar = page.split('class="settings-nav"')[1].split("</nav>")[0]
    assert f'href="{reverse("modules:index")}" aria-current="page"' in bar and reverse("modules:index") not in more


def test_packages_are_situations_blocks_are_topics_or_tools():
    """request, 2026-12-05: a package (a phase of life, an illness ...) is never
    named like one of its building blocks; weight is three situations."""
    from django.utils import translation

    from modules.registry import MODULES, PACKAGES

    with translation.override("de"):
        for p in PACKAGES.values():
            assert str(p.name) not in {str(MODULES[m].name) for m in p.modules}, p.key
        assert str(PACKAGES["bloodpressure"].name) == "Blutdruck im Blick"  # no disease names (ADR-0106)
        assert {"weight", "underweight", "eating"} <= set(PACKAGES)
        assert {"men", "sexuality"} <= set(PACKAGES["men"].modules)


# --- Which modules the data sources fill (ADR-0082) ----------------------------------------------


def _connect(user, source, off=()):
    from sources.models import SourceConnection

    with subject_context(user.subject_id):
        SourceConnection.objects.create(
            subject_id=user.subject_id, source=source, status="active", switched_off=list(off)
        )


def test_the_sources_say_which_modules_they_fill(alice):
    from modules.service import fed_by_sources

    _connect(alice, "garmin", off=["sleep"])
    _connect(alice, "hevy")
    with subject_context(alice.subject_id):
        fed = fed_by_sources(alice.subject_id)
    assert fed["training"]["mine"] == ["Garmin", "Hevy"]
    assert fed["stress"]["mine"] == ["Garmin"]
    assert "Garmin" not in fed["sleep"]["mine"] + fed["sleep"]["possible"]  # its sleep is switched off
    assert "ResMed" in fed["sleep"]["possible"] and "ResMed" in fed["cpap"]["possible"]
    assert fed["nutrition"]["mine"] == ["Garmin"] and "fddb" in fed["nutrition"]["possible"]  # Garmin: drinking
    assert set(fed["goals"]["mine"]) == {"Garmin", "Hevy"}  # goals work with any data
    assert "diary" not in fed  # entered by hand, no source fills it
    # ADR-0173: a topic counts only for the data it is about, not for the
    # sleep or training it shows next to it; diaries never
    assert fed["glucose"]["mine"] == [] and "Garmin" not in fed["glucose"]["possible"]
    assert "headache" not in fed and "shifts" not in fed
    assert fed["alcohol"]["mine"] == []


def test_a_module_for_a_few_values_counts_as_filled_only_when_a_source_delivered_them(alice):
    """ADR-0173: "Akute Beschwerden" was listed with the data sources; its page shows only the body
    temperature, and none of the connected sources delivers it."""
    from django.utils import timezone

    from conftest import db_role
    from health.models import Observation
    from modules.service import fed_by_sources
    from sources.models import RawRecord
    from sources.sync import payload_hash

    _connect(alice, "garmin")

    def observe(code):
        with db_role("kindly_owner"), subject_context(alice.subject_id):
            now = timezone.now()
            raw = RawRecord.objects.create(
                subject_id=alice.subject_id, source="garmin", external_account_id="acc", data_type="daily",
                source_key=code, payload={}, payload_sha256=payload_hash({}), occurred_at=now, first_seen_at=now,
                last_seen_at=now,
            )  # fmt: skip
            Observation.objects.create(
                subject_id=alice.subject_id, raw_record=raw, source="garmin", mapper="test@1", provenance="device",
                tz="Europe/Berlin", concept_id=code, day=timezone.localdate(), value=37.0, original_value=37.0,
            )  # fmt: skip

    observe("loinc:40443-4")  # a resting pulse: vitals, but not what the page shows
    with subject_context(alice.subject_id):
        fed = fed_by_sources(alice.subject_id)
    assert fed["illness"] == {"mine": [], "possible": []}
    assert "recovery" not in fed  # its pages show only what the person notes
    observe("loinc:8310-5")  # a body temperature from the watch
    with subject_context(alice.subject_id):
        assert fed_by_sources(alice.subject_id)["illness"]["mine"] == ["Garmin"]


def test_both_views_show_what_the_sources_fill(client, alice):
    _connect(alice, "hevy")
    packages = modules_page(client)
    assert packages["sources"] == ["Hevy"]
    assert ("training", False, ["Hevy"]) in [(m["key"], m["on"], m["sources"]) for m in packages["from_sources"]]
    assert "Fills up with" not in packages["text"] and "Füllt sich mit" not in packages["text"]  # no extra text
    single = modules_page(client, "?tab=modules")
    rows = {m["key"]: m for area in single["areas"] for m in area["modules"]}
    assert rows["training"]["sources"] == ["Hevy"] and not rows["training"]["on"]  # marked as filled by the source
    client.post(reverse("modules:index"), {"action": "on", "module": "training"})
    from modules.service import active

    alice.refresh_from_db()
    assert "training" in active(alice)


def test_without_sources_it_points_to_connecting_them(client):
    page = modules_page(client)
    assert page["connect"] == reverse("sources:index") and page["sources"] == [] and page["from_sources"] == []


def test_apps_register_their_modules_in_the_known_order():
    """ADR-0098: each app registers its own modules; the order of the list stays."""
    from core.modules import MODULES

    assert [k for k, m in MODULES.items() if m.source == "code"] == [
        "diary",
        "skills",
        "activities",
        "crisis",
        "early",
        "questionnaires",
        "stress",
        "mindfulness",
        "pain",
        "headache",
        "illness",
        "energy",
        "glucose",
        "cycle",
        "fertility",
        "pregnancy",
        "postpartum",
        "menopause",
        "bloodpressure",
        "men",
        "sexuality",
        "checkups",
        "meds",
        "plan",
        "lab",
        "visit",
        "emergency",
        "sleep",
        "cpap",
        "sleepcare",
        "training",
        "nutrition",
        "habits",
        "goals",
        "analysis",
        "focus",
        "shifts",
        "alcohol",
        "smokefree",
        "recovery",
    ]


def test_modules_and_packages_over_the_api(client, alice):
    """The app sends what the page's forms sent; the server says where the page is loaded again, and what it has
    to say waits there (menu and tabs follow the modules)."""
    from modules.service import active

    def act(**values):
        return client.post("/api/v1/modules", {"values": values}, content_type="application/json").json()["next"]

    def on():
        alice.refresh_from_db()
        return active(alice)

    assert act(action="package", package="pain") == reverse("modules:index") and {"pain", "meds"} <= on()
    assert act(action="toggle", package="pain", module="meds") == f"{reverse('modules:index')}?package=pain#p-pain"
    assert "meds" not in on()
    assert "missing=skills" in act(action="on", module="skills") and "skills" not in on()  # the note first
    assert act(action="on", module="skills", consent=True, next="/diary/") == "/diary/" and "skills" in on()
    assert act(action="on", module="meds", next="//evil.example/") == reverse("modules:index")  # only own addresses
    assert act(action="save", module=["diary", "nonsense"]) == reverse("modules:index") + "?tab=modules"
    assert on() == {"diary"}
    assert "Gespeichert" in client.get(reverse("modules:index")).content.decode()  # said on the page loaded next
    assert act(action="nonsense") == reverse("modules:index")
    page = client.get("/api/v1/modules?package=pain&missing=meds").json()
    assert page["highlight"] == "pain" and page["missing"]["key"] == "meds" and not page["missing"]["consent"]


def test_existing_accounts_get_the_analyses_once(make_user):
    """ADR-0169: accounts that chose their modules before get the analyses switched on by a migration."""
    import importlib
    from types import SimpleNamespace

    from django.db import connections

    from core.models import ProfileSettings

    user = make_user("ana@example.com", modules=["diary"])
    with subject_context(user.subject_id):
        ProfileSettings.objects.filter(subject_id=user.subject_id).update(modules=["diary"])  # chosen before
    migration = importlib.import_module("core.migrations.0017_analysis_for_everyone")
    migration.switch_on(None, SimpleNamespace(connection=connections["data"]))
    migration.switch_on(None, SimpleNamespace(connection=connections["data"]))  # twice: once in the list
    with subject_context(user.subject_id):
        assert ProfileSettings.objects.get(subject_id=user.subject_id).modules.count("analysis") == 1
