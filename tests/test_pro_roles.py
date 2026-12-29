"""
The professional views per role (docs/auftrag-fachrollen-ui-2026-12-10.md, ADR-0157): the register of roles, the
start page and person view of each role, how values are shown by their kind, the navigation. What a professional
sees is still decided by the share alone. All people and data are synthetic.
"""

from datetime import timedelta

import pytest
from django.utils import timezone

from conftest import db_role
from core.rls import ensure_subject, subject_context
from sharing.context import viewing
from sharing.models import DataTypeDomain, Share

pytestmark = pytest.mark.django_db


def pro(make_user, email="doc@example.com", profession="doctor", name="Dr. Synthetic"):
    user = make_user(email, kind="professional")
    user.profession, user.first_name, user.review = profession, name, "approved"
    user.save()
    return user


def share_with(
    owner, grantee, role="doctor", domains=("vitals", "body", "sleep"), items=("values", "history", "normal"), **extra
):
    ensure_subject(owner.subject_id)
    with db_role("kindly_owner"), subject_context(owner.subject_id):
        return Share.objects.create(
            subject_id=owner.subject_id,
            grantee_id=grantee.subject_id,
            grantee_hmac="0" * 64,
            label="Synthetic",
            role=role,
            domains=list(domains),
            items=list(items),
            consent_version="share-consent/1",
            **extra,
        )


def observe(user, code, values: dict, source="manual"):
    """Daily values {days ago: value} of one concept, as the worker stores them."""
    from health.models import Observation
    from sources.models import RawRecord

    ensure_subject(user.subject_id)
    with db_role("kindly_owner"), subject_context(user.subject_id):
        raw, _new = RawRecord.objects.get_or_create(
            subject_id=user.subject_id,
            source="kindly",
            external_account_id="synthetic",
            data_type="manual",
            source_key="synthetic",
            defaults={
                "payload": {},
                "payload_sha256": "0" * 64,
                "first_seen_at": timezone.now(),
                "last_seen_at": timezone.now(),
            },
        )
        for ago, value in values.items():
            day = timezone.localdate() - timedelta(days=ago)
            Observation.objects.create(
                subject_id=user.subject_id,
                raw_record=raw,
                source=source,
                mapper="test@1",
                provenance="self",
                tz="Europe/Berlin",
                day=day,
                concept_id=code,
                value=value,
                original_value=value,
            )


# --- AP0 ------------------------------------------------------------------------------------------


def test_glucose_belongs_to_its_area_even_with_the_module_off(settings):
    assert not settings.KINDLY_GLUCOSE  # the tests run with the switch off, like migrate used to (FUI-04)
    assert DataTypeDomain.objects.filter(source="libreview", data_type="glucose", domain="glucose").exists()
    assert DataTypeDomain.objects.filter(source="dexcom", data_type="egvs", domain="glucose").exists()


def test_a_share_of_glucose_shows_the_sensor_values_to_the_professional(make_user):
    from sources.models import RawRecord

    alice, doc = make_user("alice@example.com"), pro(make_user, profession="diabetes")
    share_with(alice, doc, role="doctor", domains=("glucose",))
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        for source, data_type in (("libreview", "glucose"), ("demo", "steps")):
            RawRecord.objects.create(
                subject_id=alice.subject_id,
                source=source,
                external_account_id="SYN-1",
                data_type=data_type,
                source_key="1",
                payload={"synthetic": True},
                payload_sha256="0" * 64,
                first_seen_at=timezone.now(),
                last_seen_at=timezone.now(),
            )
    with subject_context(doc.subject_id), viewing(alice.subject_id):
        seen = list(RawRecord.objects.filter(subject_id=alice.subject_id).values_list("source", flat=True))
    assert seen == ["libreview"]


def test_the_focus_card_names_the_day_of_its_seven_day_average():
    from sharing import present

    assert present._day("2026-12-09").isoformat() == "2026-12-09"
    assert present._day(None) is None


# --- AP1: one register ----------------------------------------------------------------------------


def test_every_profession_has_exactly_one_view_with_focus_columns_and_widgets():
    from accounts.models import PROFESSIONS
    from home.widgets import PRO_KINDS
    from sharing.roles import REGISTER, RELATIONS

    for key, _label in PROFESSIONS:
        view = REGISTER[key]
        assert view.focus and view.widgets, key
        assert view.columns or not any(k == "overview" for row in view.widgets for k, _w, *_h in row), key
        assert view.relation in RELATIONS, key
        for row in view.widgets:
            assert sum(w for _k, w, *_h in row) <= 12 and all(k in PRO_KINDS for k, _w, *_h in row), (key, row)
    assert REGISTER["relative"].focus and not REGISTER["relative"].clinical and not REGISTER["peer"].clinical


def test_every_relation_of_the_form_is_taken_by_the_kind_of_account_it_is_for(make_user):
    from sharing.context import claim_shares, email_hmac
    from sharing.domains import PRIVATE_ROLES, ROLES

    alice = make_user("alice@example.com")
    for number, role in enumerate(r for r in ROLES if r not in PRIVATE_ROLES):
        relative = role == "relative"
        email = f"p{number}@example.com"
        who = make_user(email, kind="relative" if relative else "professional")
        if not relative:
            who.review = "approved"
            who.save()
        ensure_subject(alice.subject_id)
        with db_role("kindly_owner"), subject_context(alice.subject_id):
            Share.objects.create(
                subject_id=alice.subject_id,
                grantee_hmac=email_hmac(email),
                label="Synthetic",
                role=role,
                domains=["activity"],
                items=["values"],
                consent_version="share-consent/1",
            )
        claim_shares(who)
        with db_role("kindly_owner"), subject_context(alice.subject_id):
            assert Share.objects.get(role=role).grantee_id == who.subject_id, role


def test_a_pregnant_person_can_share_with_a_midwife_and_gets_her_areas_suggested(make_user):

    from test_sharing import signed_in

    make_user("alice@example.com")
    from conftest import share_form

    client = signed_in("alice@example.com")
    usual = share_form(client, "midwife", usual="1")
    assert set(usual["by_name"]["domains"]["values"]) >= {"women", "vitals", "body"} and usual["usual_on"]
    plain = share_form(client, "midwife")
    assert plain["by_name"]["domains"]["values"] == [] and not plain["usual_on"] and plain["usual"]  # nothing ticked
    groups = {r["key"]: r["group"] for r in client.get("/api/v1/sharing/relations").json()}
    assert groups["midwife"] == "medical" and {"medical", "counselling", "relative", "private"} == set(groups.values())


def test_the_relative_account_gets_the_columns_of_the_relatives_view(make_user):
    from sharing import dashboard
    from sharing.roles import BP, REGISTER

    alice, carer = make_user("alice@example.com"), make_user("carer@example.com", kind="relative")
    share_with(alice, carer, role="relative", domains=("vitals", "body", "sleep"))
    observe(alice, "kindly:hydration.intake", {1: 1500, 2: 1600})
    observe(alice, "loinc:93832-4", {1: 7.0, 2: 6.5})
    with subject_context(carer.subject_id):
        entries = dashboard.people(carer)
    shown = [c["code"] for c in dashboard.overview(carer, entries)["columns"]]
    assert shown and set(shown) <= {c if isinstance(c, str) else c[0] for c in REGISTER["relative"].columns} | {BP}


def test_the_head_names_the_relation_only_when_it_is_not_the_own_profession(make_user):
    from types import SimpleNamespace

    from sharing.roles import relation_named_differently

    doctor = SimpleNamespace(is_professional=True, profession="psychotherapist")
    assert not relation_named_differently(doctor, SimpleNamespace(role="therapist"))
    assert relation_named_differently(doctor, SimpleNamespace(role="doctor"))


# --- AP4: by the kind of value ----------------------------------------------------------------------


def _concepts():
    from health.models import catalogue

    return catalogue()


def _days(values):
    """[oldest, ..., today] -> {day: value}"""
    today = timezone.localdate()
    return {today - timedelta(days=len(values) - 1 - n): v for n, v in enumerate(values) if v is not None}


def test_a_yes_or_no_is_counted_in_days_not_averaged_to_zero():
    from django.utils import translation

    from sharing import kinds

    with translation.override("de"):
        found = kinds.summary(
            "kindly:recovery.used",
            {"kindly:recovery.used": _days([1, 0, 0, 1, 0, 1, 0])},
            _concepts(),
            timezone.localdate(),
        )
    assert found["kind"] == "yes_no" and found["main"] == "3 von 7" and found["value"] == 3


def test_a_level_shows_its_highest_and_an_amount_its_sum():
    from sharing import kinds

    concepts = _concepts()
    level = kinds.summary("kindly:women.bleeding", {"kindly:women.bleeding": _days([1, 3, 2, 1, 0, 1, 1])}, concepts)
    assert level["kind"] == "level" and level["value"] == 3
    drinks = kinds.summary("kindly:alcohol.drinks", {"kindly:alcohol.drinks": _days([2, 0, 0, 4, 0, 1, 0])}, concepts)
    assert drinks["kind"] == "amount" and drinks["value"] == 7


def test_blood_pressure_is_one_card_and_the_lab_value_of_last_month_is_not_old(make_user):
    from sharing import present

    concepts = _concepts()
    data = {
        "loinc:8480-6": _days([130, 126, 124]),
        "loinc:8462-4": _days([85, 83, 84]),
        "loinc:4548-4": {timezone.localdate() - timedelta(days=33): 6.1},
    }
    found = present.focus(data, concepts, "doctor")
    codes = [r["code"] for r in found["rows"]]
    assert codes.count("bp") == 1 and "loinc:8462-4" not in codes and "loinc:8480-6" not in codes
    bp = next(r for r in found["rows"] if r["code"] == "bp")
    assert bp["main"] == "127/84"
    [lab] = found["labs"]
    assert lab["code"] == "loinc:4548-4" and not lab["stale"]


def test_peer_support_and_relatives_see_no_normal_ranges():
    from sharing import present

    normal = [
        {
            "code": "loinc:93832-4",
            "name": "Schlaf",
            "state": "above",
            "worse": "below",
            "value": "7,0",
            "low": "6",
            "high": "6,5",
            "words": "über",
            "unit": "h",
            "day": timezone.localdate(),
        }
    ]
    data = {"loinc:93832-4": _days([7, 7, 7])}
    assert present.focus(data, _concepts(), "peer", normal)["rows"][0]["normal"] is None
    assert present.focus(data, _concepts(), "doctor", normal)["rows"][0]["normal"] is not None


# --- AP3: the start page of each role ---------------------------------------------------------------


@pytest.mark.parametrize("profession", ["doctor", "psychotherapist", "addiction", "midwife", "trainer", "peer"])
def test_the_start_page_of_each_role_is_its_register_entry(make_user, profession):
    from home import widgets as W

    who = pro(make_user, profession=profession)
    planned = [k for k, *_rest in W.pro_plan(who)]
    layout = W.pro_defaults({"shares": []}, who)
    assert [w["type"] for w in sorted(layout, key=lambda w: (w["y"], w["x"]))] == planned
    from sharing.roles import REGISTER

    expected = [k for row in REGISTER[profession].widgets for k, _w, *_h in row if k in W.pro_kinds(user=who)]
    assert planned == expected


def test_an_untouched_old_start_page_gets_the_role_and_an_arranged_one_stays(make_user):
    from django.test import Client

    from conftest import login
    from home import widgets as W
    from home.models import HomeLayout

    alice, doc = make_user("alice@example.com"), pro(make_user)
    share_with(alice, doc)
    old = [
        {"id": f"w{n}", "type": k, "x": x, "y": y, "w": w, "h": h, "s": {}}
        for n, (k, x, y, w, h) in enumerate(W.OLD_PRO_DEFAULT, start=1)
    ]
    with subject_context(doc.subject_id):
        HomeLayout.objects.create(subject_id=doc.subject_id, widgets=old)
    client = Client()
    login(client, "doc@example.com")
    assert [w["type"] for w in client.get("/").context["widgets"]][:2] == ["since", "messages"]
    arranged = [{"id": "w1", "type": "people", "x": 0, "y": 0, "w": 4, "h": 5, "s": {}}]
    with subject_context(doc.subject_id):
        HomeLayout.objects.filter(subject_id=doc.subject_id).update(widgets=arranged)
    assert [w["type"] for w in client.get("/").context["widgets"]] == ["people"]


def test_use_week_counts_three_of_seven_and_quiet_lists_who_sent_nothing(make_user):
    from sharing import dashboard

    counsellor = pro(make_user, "sucht@example.com", "addiction")
    emil, karl, jonas = (make_user(f"{n}@example.com") for n in ("emil", "karl", "jonas"))
    share_with(emil, counsellor, role="addiction", domains=("consumption", "mind"))
    observe(emil, "kindly:recovery.used", {6: 1, 5: 0, 4: 0, 3: 1, 2: 0, 1: 1, 0: 0})
    for who, ago in ((karl, 9), (jonas, 12)):
        share_with(who, counsellor, role="addiction", domains=("consumption",))
        observe(who, "kindly:recovery.used", {ago: 0, ago + 1: 1})
    with subject_context(counsellor.subject_id):
        entries = dashboard.people(counsellor, {"use_week", "quiet"})
    by_name = {e["share"].subject_id: e for e in entries}
    assert by_name[emil.subject_id]["use"]["days7"] == 3
    quiet = dashboard.quiet(entries)
    assert [e["share"].subject_id for e in quiet] == [jonas.subject_id, karl.subject_id]
    assert [e["quiet"] for e in quiet] == [12, 9]


def test_a_column_only_appears_when_a_third_of_the_people_have_it(make_user):
    from sharing import dashboard

    doc = pro(make_user)
    people = [make_user(f"p{n}@example.com") for n in range(4)]
    for n, person in enumerate(people):
        share_with(person, doc, domains=("vitals", "sleep", "breathing"))
        observe(person, "loinc:40443-4", {1: 60 + n, 2: 61})
    observe(people[0], "kindly:cpap.ahi", {1: 4.0, 2: 5.0})  # one of four: not a column for all
    with subject_context(doc.subject_id):
        entries = dashboard.people(doc)
    columns = [c["code"] for c in dashboard.overview(doc, entries)["columns"]]
    assert "loinc:40443-4" in columns and "kindly:cpap.ahi" not in columns


def test_an_account_without_shares_gets_three_steps_instead_of_empty_widgets(make_user):
    from django.test import Client

    from conftest import login

    pro(make_user)
    client = Client()
    login(client, "doc@example.com")
    page = client.get("/")
    assert page.status_code == 200 and "home/pro_start.html" in [t.name for t in page.templates]
    assert page.content.decode().count("<h2>") == 3


# --- AP2: navigation and one list of the people ---------------------------------------------------------


def _client(email):
    from django.test import Client

    from conftest import login

    client = Client()
    login(client, email)
    return client


def test_every_page_of_the_professional_view_marks_exactly_one_menu_entry(make_user):
    import re

    alice, doc = make_user("alice@example.com"), pro(make_user)
    share = share_with(alice, doc)
    client = _client("doc@example.com")
    from django.urls import reverse

    for url, current in (
        ("/", "Übersicht"),
        (reverse("care:index"), "Personen"),
        (reverse("care:person", args=[share.pk]), "Personen"),
        (reverse("care:messages"), "Nachrichten"),
    ):
        html = client.get(url).content.decode()
        head = html.split('class="main-nav"', 1)[1].split("</nav>", 1)[0]
        marked = re.findall(r'aria-current="page">(?:<svg.*?</svg>)?<span>([^<]+)</span>', head)
        assert marked == [current], (url, marked)
        assert 'class="tabbar tabbar--pro"' in html  # the same three on the phone
    assert "Themen" not in client.get("/").content.decode().split('class="main-nav"', 1)[1].split("</nav>", 1)[0]


def test_the_list_finds_by_name_and_sorts_the_oldest_data_first(make_user):
    from django.urls import reverse

    doc = pro(make_user)
    anna, bert, cleo = (make_user(f"{n}@example.com") for n in ("anna", "bert", "cleo"))
    for who, ago in ((anna, 1), (bert, 20), (cleo, 5)):
        who.official_name = who.email.split("@")[0].capitalize()
        who.save()
        share_with(who, doc)
        observe(who, "loinc:40443-4", {ago: 60})
    client = _client("doc@example.com")
    found = client.get(reverse("care:index"), {"q": "anna"}).context["table"]["rows"]
    assert [r["entry"]["share"].subject_id for r in found] == [anna.subject_id]
    by_data = client.get(reverse("care:index"), {"sort": "data"}).context["table"]["rows"]
    assert [r["entry"]["share"].subject_id for r in by_data] == [bert.subject_id, cleo.subject_id, anna.subject_id]


# --- AP5: the person view of each role --------------------------------------------------------------------


def _h2(html):
    import re

    main = html.split("<main", 1)[1]
    return [re.sub(r"<[^>]+>", "", h).strip() for h in re.findall(r"<h2[^>]*>(.*?)</h2>", main, re.S)]


def test_the_sections_of_the_person_view_follow_the_role(make_user):
    from django.urls import reverse

    therapist = pro(make_user, "psy@example.com", "psychotherapist")
    counsellor = pro(make_user, "sucht@example.com", "addiction")
    emil = make_user("emil@example.com")
    for who, role in ((therapist, "therapist"), (counsellor, "addiction")):
        share_with(emil, who, role=role, domains=("mind", "sleep", "consumption"), items=("values", "history"))
    observe(emil, "kindly:mind.mood", {1: 60, 2: 55, 3: 50})
    observe(emil, "kindly:recovery.used", {1: 1, 2: 0, 3: 1})
    observe(emil, "loinc:93832-4", {1: 7, 2: 6.5})
    with db_role("kindly_owner"), subject_context(emil.subject_id):
        shares = {s.grantee_id: s.pk for s in Share.objects.filter(subject_id=emil.subject_id)}
    psy = _h2(
        _client("psy@example.com").get(reverse("care:person", args=[shares[therapist.subject_id]])).content.decode()
    )
    sucht = _h2(
        _client("sucht@example.com").get(reverse("care:person", args=[shares[counsellor.subject_id]])).content.decode()
    )
    assert psy.index("Tagebuch: die letzten sieben Tage") < psy.index("Sicht für die Psychotherapie"), psy
    assert sucht[0].startswith("Konsumkalender") or sucht[1].startswith("Konsumkalender"), sucht
    assert "Übliche Bereiche" not in psy  # normal ranges only in the cards (AP5.3)


def test_the_person_view_links_into_the_conversation_where_messages_are_possible(make_user):
    from django.urls import reverse

    alice, doc = make_user("alice@example.com"), pro(make_user)
    carer = make_user("carer@example.com", kind="relative")
    to_doc, to_carer = share_with(alice, doc), share_with(alice, carer, role="relative")
    page = _client("doc@example.com").get(reverse("care:person", args=[to_doc.pk])).content.decode()
    assert reverse("care:message_thread", args=[to_doc.pk]) in page
    page = _client("carer@example.com").get(reverse("care:person", args=[to_carer.pk])).content.decode()
    assert reverse("care:message_thread", args=[to_carer.pk]) not in page  # no messages with relatives (ADR-0153)


# --- AP6: the relative account ---------------------------------------------------------------------------


def test_a_relative_with_one_person_gets_that_person_and_acting_on_the_start_page_in_plain_words(make_user):
    from django.urls import reverse

    dieter, carer = make_user("dieter@example.com"), make_user("carer@example.com", kind="relative")
    dieter.official_name = "Dieter Synthetic"
    dieter.save()
    share = share_with(
        dieter, carer, role="relative", domains=("vitals", "medication", "body"), items=("values", "history", "proxy")
    )
    observe(dieter, "loinc:8480-6", {0: 135, 1: 130})
    observe(dieter, "loinc:8462-4", {0: 85, 1: 82})
    client = _client("carer@example.com")
    home = client.get("/")
    types = [w["type"] for w in home.context["widgets"]]
    assert types[0] == "care_today" and "messages" not in types and "overview" not in types
    html = home.content.decode()
    assert reverse("care:act", args=[share.pk]) in html and "Für Dieter Synthetic handeln" in html
    pages = [
        html,
        client.get(reverse("care:person", args=[share.pk])).content.decode(),
        client.get(reverse("care:index")).content.decode(),
    ]
    for page in pages:
        assert "begleite" not in page.lower(), page[:200]
    nav = html.split('class="main-nav"', 1)[1].split("</nav>", 1)[0]
    assert "Dieter" in nav and "Nachrichten" not in nav


# --- AP7: the focus editor --------------------------------------------------------------------------------


def test_the_focus_editor_is_one_list_and_works_without_javascript(make_user):
    import re

    from django.urls import reverse

    alice, doc = make_user("alice@example.com"), pro(make_user)
    share = share_with(alice, doc, domains=("sleep",))
    client = _client("doc@example.com")
    url = reverse("care:focus", args=[share.pk])
    page = client.get(url).content.decode()
    main = page.split("<main", 1)[1].split("</main>", 1)[0]
    words = re.sub(r"<[^>]+>", " ", main).split()
    assert len(words) < 2000, len(words)
    assert main.count("<select") == 1
    added = client.post(url, {"act": "add", "add_code": "kindly:mind.mood"})
    rows = added.context["rows"]
    assert rows[-1]["code"] == "kindly:mind.mood" and rows[-1]["open"]  # marked before sending: opens an area
    assert "Grund nötig" in added.content.decode()


# --- AP10: a second factor for professional accounts (ADR-0158) ---------------------------------------------


def test_an_approved_professional_needs_a_second_factor_after_the_transition(make_user, settings):
    from datetime import date

    from django.urls import reverse

    doc = pro(make_user)
    waiting = make_user("wait@example.com", kind="professional")
    waiting.review = "pending"
    waiting.save()
    settings.KINDLY_PRO_MFA_FROM = date.today()
    page = _client("doc@example.com").get("/")
    assert page.status_code == 200 and "zweiten Faktor" in page.content.decode()  # the banner in the transition
    settings.KINDLY_PRO_MFA_FROM = date.today() - timedelta(days=30)
    doc.date_joined = timezone.now() - timedelta(days=30)
    doc.save()
    assert _client("doc@example.com").get("/").url == reverse("mfa_index")
    assert _client("doc@example.com").get(reverse("care:index")).url == reverse("mfa_index")
    waiting.date_joined = timezone.now() - timedelta(days=30)
    waiting.save()
    assert _client("wait@example.com").get(reverse("care:index")).url == reverse("care:waiting")  # in review: waits


def test_a_relative_account_is_advised_but_not_made_to(make_user, settings):
    from datetime import date

    from django.urls import reverse

    make_user("carer@example.com", kind="relative").__class__.objects.filter(email="carer@example.com").update(
        date_joined=timezone.now() - timedelta(days=60)
    )
    settings.KINDLY_PRO_MFA_FROM = date.today() - timedelta(days=60)
    client = _client("carer@example.com")
    assert client.get(reverse("care:index")).status_code == 200
    assert "Wir empfehlen ihn" in client.get(reverse("personal_settings")).content.decode()


# --- AP8: the start page does not grow faster than the people ---------------------------------------------


def test_the_start_page_needs_a_fixed_number_of_queries_per_person(make_user):
    from django.db import connections
    from django.test.utils import CaptureQueriesContext

    doc = pro(make_user)
    client = _client("doc@example.com")

    def queries():
        with CaptureQueriesContext(connections["default"]) as a, CaptureQueriesContext(connections["data"]) as b:
            assert client.get("/").status_code == 200
        return len(a) + len(b)

    counts = {}
    for n in range(20):
        person = make_user(f"q{n}@example.com")
        share_with(person, doc)
        observe(person, "loinc:40443-4", {1: 60, 2: 61, 3: 62})
        if n + 1 in (5, 20):
            counts[n + 1] = queries()
    assert (counts[20] - counts[5]) / 15 <= 8, counts


def test_training_sessions_are_not_called_signed_in_devices():
    """ "Sessions" also means the places one is signed in: a trainer read "Angemeldete Geräte: 3 von 7"."""
    from django.utils import translation

    from sharing.kinds import SESSIONS, SHORT

    with translation.override("de"):
        assert str(SHORT[SESSIONS]) == "Einheiten"


def test_kinds_of_training_are_said_in_words():
    from django.utils import translation

    from health.trainings import activity_name

    with translation.override("de"):
        assert activity_name("strength_training") == "Krafttraining" and activity_name("running") == "Laufen"
        assert activity_name("table_tennis") == "table tennis" and activity_name("") == ""
