"""Invitations, links with an access code, chosen items, professional
accounts (ADR-0033)."""

import re
from datetime import timedelta

import pytest
from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model
from django.db import ProgrammingError, connections, transaction
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from conftest import PASSWORD, login, my_shares
from core.rls import subject_context
from sharing import links
from sharing.context import claim_shares, guest_viewing
from sharing.models import Share, ShareAccess
from test_health import GARMIN_DAILY, GARMIN_SLEEP, add, recent, translate
from test_sharing import signed_in

pytestmark = pytest.mark.django_db


@pytest.fixture
def alice(make_user):
    user = make_user("alice@example.com")
    add(user, "garmin", "daily_summaries", recent(GARMIN_DAILY), key="d")  # activity: steps, resting pulse ...
    add(user, "garmin", "sleep", recent(GARMIN_SLEEP), key="s")  # sleep
    translate(user)
    return user


def new_link(client, domains=("activity",), items=("values",), duration="7"):
    return client.post(
        reverse("sharing:new"),
        {
            "role": "doctor",
            "kind": "link",
            "label": "Dr. Synthetic",
            "domains": list(domains),
            "items": list(items),
            "link_duration": duration,
            "consent": "on",
            "official_name": "Alice Example",
        },
    )


def created(client):
    assert b'id="app"' in client.get(reverse("sharing:link_created")).content  # the app's page while a link waits
    shown = client.get("/api/v1/sharing/link").json()
    assert re.fullmatch(r"https?://[^/]+/s/[^/]+/", shown["url"]) and re.fullmatch(r"[A-Z0-9-]+", shown["code"])
    assert shown["until"] and client.get("/api/v1/sharing/link").status_code == 404  # handed out once
    return shown["url"].split("://", 1)[1].split("/", 1)[1], shown["code"]  # path, code


def test_link_with_code_shows_only_the_shared_areas_for_a_limited_time(alice):
    owner = signed_in("alice@example.com")
    assert new_link(owner).url == reverse("sharing:link_created")
    path, code = created(owner)
    path = "/" + path
    assert owner.get(reverse("sharing:link_created")).url == reverse("sharing:index")  # shown only once
    with subject_context(alice.subject_id):
        share = Share.objects.get()
    assert share.kind == "link" and share.token_hash and code.replace("-", "") not in share.code_hash
    assert timedelta(days=6) < share.valid_until - timezone.now() <= timedelta(days=7)

    guest = Client()
    page = guest.get(path)
    assert page.status_code == 200 and 'name="code"' in page.content.decode()
    assert guest.get(path + "view/").url == path  # no data without the code
    wrong = guest.post(path, {"code": "AAAA-AAAA"})
    assert "nicht richtig" in wrong.content.decode()
    assert guest.post(path, {"code": code.lower()}).url == path + "view/"  # case and dash do not matter
    view = guest.get(path + "view/").content.decode()
    assert "Schritte" in view and "Schlafdauer" not in view  # sleep is not shared
    with subject_context(alice.subject_id):
        assert Share.objects.get().failed_attempts == 1 and ShareAccess.objects.exists()

    owner.post(reverse("sharing:revoke", args=[share.pk]))
    assert guest.get(path + "view/").status_code == 404  # ended: closed at once


def test_too_many_wrong_codes_lock_the_link(alice):
    owner = signed_in("alice@example.com")
    new_link(owner)
    path, code = created(owner)
    path = "/" + path
    guest = Client()
    for _ in range(10):
        guest.post(path, {"code": "BBBB-BBBB"})
    assert guest.post(path, {"code": code}).status_code == 404
    assert [s["state"] for s in my_shares(owner)] == ["locked"]


def test_a_guest_cannot_widen_a_link(alice):
    owner = signed_in("alice@example.com")
    new_link(owner)
    path, _code = created(owner)
    token = path.split("/")[1]
    with pytest.raises(ProgrammingError, match="permission denied"):
        with guest_viewing(links.token_hash(token)), connections["data"].cursor() as cursor:
            cursor.execute("UPDATE share SET domains = ARRAY['activity','sleep','lab']")


def test_items_decide_what_is_shown_and_the_owner_can_change_them(alice, make_user):
    bob = make_user("bob@example.com", kind="professional")  # only professionals take shares (ADR-0153)
    bob.review = "approved"
    bob.save()
    owner = signed_in("alice@example.com")
    owner.post(
        reverse("sharing:new"),
        {
            "role": "doctor",
            "kind": "account",
            "label": "Bob",
            "email": "bob@example.com",
            "domains": ["activity"],
            "items": ["values"],
            "duration": "0",
            "consent": "on",
            "official_name": "Alice Example",
        },
    )
    claim_shares(bob)
    reader = signed_in("bob@example.com")
    [s] = reader.get(reverse("care:index")).context["shares"]
    page = reader.get(reverse("care:person", args=[s.pk]))
    assert "values" in page.context["shown"] and "table" not in page.context["shown"]
    assert reader.get(reverse("care:export", args=[s.pk])).status_code == 404  # not chosen
    assert reader.get(reverse("sharing:edit", args=[s.pk])).status_code in (302, 404)  # only the owner changes it
    owner.post(
        reverse("sharing:edit", args=[s.pk]),
        {"label": "Bob", "role": "doctor", "domains": ["activity"], "items": ["values", "table", "export"]},
    )
    page = reader.get(reverse("care:person", args=[s.pk]))
    assert "table" in page.context["shown"]
    csv = reader.get(reverse("care:export", args=[s.pk]))
    assert csv["Content-Type"].startswith("text/csv") and "loinc:41950-7" in csv.content.decode()
    assert "93832-4" not in csv.content.decode()  # sleep not shared


def test_the_other_side_sees_the_full_name_never_the_nickname(alice, make_user):
    alice.first_name = "Lissy"
    alice.save()
    bob = make_user("bob@example.com", kind="professional")  # only professionals take shares (ADR-0153)
    bob.review = "approved"
    bob.save()
    owner = signed_in("alice@example.com")
    data = {
        "role": "doctor",
        "kind": "account",
        "label": "Bob",
        "email": "bob@example.com",
        "domains": ["activity"],
        "items": ["values"],
        "duration": "0",
        "consent": "on",
    }
    assert owner.post(reverse("sharing:new"), data).status_code == 302 and not Share.objects.exists()
    told = owner.post(
        "/api/v1/sharing/new?role=doctor", {"values": {**data, "consent": True}}, content_type="application/json"
    ).json()
    wrong = [f["name"] for f in told["page"]["form"]["fields"] if f["errors"]]
    assert told["made"] == "" and wrong == ["official_name"]  # needed to share
    owner.post(reverse("sharing:new"), {**data, "official_name": "Alice Example"})
    alice.refresh_from_db()
    assert alice.official_name == "Alice Example"  # kept in the profile
    claim_shares(bob)
    page = signed_in("bob@example.com").get(reverse("care:index")).content.decode()
    assert "Alice Example" in page and "Lissy" not in page


def test_professionals_sign_up_themselves_and_see_only_whom_they_accompany(alice, settings):
    settings.KINDLY_PROFESSIONAL_SIGNUP_OPEN = True  # closed during the beta (ADR-0073), can be switched on
    client = Client()
    page = client.get(reverse("signup_professional"))
    assert page.status_code == 200 and 'name="profession"' in page.content.decode()
    response = client.post(
        reverse("signup_professional"),
        {
            "email": "doc@example.com",
            "password1": "a synthetic long passphrase 42",
            "password2": "a synthetic long passphrase 42",
            "first_name": "Dr. Synthetic",
            "profession": "doctor",
            "organisation": "Synthetic practice",
            "statement": "on",
            "address": "sie",
        },
    )
    assert response.status_code == 302
    doc = get_user_model().objects.get(email="doc@example.com")
    assert doc.is_professional and doc.profession == "doctor" and doc.first_name == "Dr. Synthetic"
    assert doc.review == "pending" and doc.review_note == "signed up themselves"  # ADR-0035
    EmailAddress.objects.filter(user=doc).update(verified=True)
    doc.set_password(PASSWORD)
    doc.save()
    pro = Client()
    login(pro, "doc@example.com")
    assert pro.get(reverse("home")).url == reverse("care:waiting")  # nobody's data before the approval
    assert pro.get(reverse("care:index")).url == reverse("care:waiting")
    doc.review = "approved"
    doc.save()
    assert pro.get(reverse("health:index")).url == reverse("home")
    assert pro.get(reverse("sources:index")).url == reverse("home")
    signed_in("alice@example.com").post(
        reverse("sharing:new"),
        {
            "role": "doctor",
            "kind": "account",
            "label": "Doctor",
            "email": "doc@example.com",
            "domains": ["activity"],
            "items": ["values"],
            "duration": "0",
            "consent": "on",
            "official_name": "Alice Example",
        },
    )
    claim_shares(doc)
    index = pro.get(reverse("care:index")).content.decode()
    assert "<h1>Personen</h1>" in index  # one list of the people (ADR-0157)
    [mine] = my_shares(signed_in("alice@example.com"))
    assert "Dr. Synthetic" in mine["who"] and mine["who_note"]  # the profession: an own statement, not checked


def test_personal_sign_up_stays_closed():
    response = Client().post(
        reverse("account_signup"),
        {
            "email": "x@example.com",
            "password1": "a synthetic long passphrase 42",
            "password2": "a synthetic long passphrase 42",
        },
    )
    assert not get_user_model().objects.filter(email="x@example.com").exists() and response.status_code in (200, 302)


def test_inviting_a_doctor_creates_a_professional_account(alice):
    signed_in("alice@example.com").post(
        reverse("sharing:new"),
        {
            "role": "doctor",
            "kind": "account",
            "label": "Doctor",
            "email": "newdoc@example.com",
            "domains": ["sleep"],
            "items": ["values"],
            "duration": "0",
            "consent": "on",
            "official_name": "Alice Example",
        },
    )
    assert get_user_model().objects.get(email="newdoc@example.com").is_professional


# --- ADR-0035: review of professional accounts, role views, start page ---------------------------


def admin_client(make_user, totp_for):
    admin = make_user("admin@example.com", staff=True)
    admin.is_superuser = True
    admin.save()
    code, _ = totp_for(admin)
    client = Client()
    login(client, "admin@example.com")
    client.post(reverse("mfa_authenticate"), {"code": code()})
    client.post(reverse("account_reauthenticate"), {"password": PASSWORD})  # an approval needs it (ADR-0141)
    return client


def test_administration_approves_professionals_without_seeing_any_data(alice, make_user, totp_for):
    from django.core import mail

    from accounts.models import SecurityEvent

    doc = make_user("doc@example.com", kind="professional")
    doc.profession, doc.first_name, doc.review, doc.review_note = (
        "doctor",
        "Dr. Synthetic",
        "pending",
        "signed up themselves",
    )
    doc.save()
    admin = admin_client(make_user, totp_for)
    page = admin.get(reverse("administration:professionals")).content.decode()
    assert "Dr. Synthetic" in page and "selbst registriert" in page
    assert "Schritte" not in page and "alice" not in page  # no data, not whose
    admin.post(reverse("administration:professional_decide", args=[doc.pk]), {"decision": "approved"})
    doc.refresh_from_db()
    assert doc.professional_approved and any("doc@example.com" in m.to for m in mail.outbox)
    assert SecurityEvent.objects.filter(user=doc, kind="professional_approved").exists()
    assert Client().get(reverse("administration:professionals")).status_code == 302  # not for others


def test_a_professional_address_like_ones_own_is_held(alice):
    signed_in("alice@example.com").post(
        reverse("sharing:new"),
        {
            "role": "doctor",
            "kind": "account",
            "label": "Doctor",
            "email": "alice+doc@example.com",
            "domains": ["sleep"],
            "items": ["values"],
            "duration": "0",
            "consent": "on",
            "official_name": "Alice Example",
        },
    )
    held = get_user_model().objects.get(email="alice+doc@example.com")
    assert held.is_professional and held.review == "pending" and "inviting person's own" in held.review_note


def test_first_sign_in_from_the_inviting_device_is_held(alice):
    from accounts.review import check_first_sign_in

    owner = Client(HTTP_USER_AGENT="Synthetic Browser 1")
    login(owner, "alice@example.com")
    owner.post(reverse("account_reauthenticate"), {"password": PASSWORD})
    owner.post(
        reverse("sharing:new"),
        {
            "role": "doctor",
            "kind": "account",
            "label": "Doctor",
            "email": "otherdoc@example.com",
            "domains": ["sleep"],
            "items": ["values"],
            "duration": "0",
            "consent": "on",
            "official_name": "Alice Example",
        },
    )
    doc = get_user_model().objects.get(email="otherdoc@example.com")
    assert doc.review == "approved" and doc.invite_fingerprint

    class Request:
        META = {"REMOTE_ADDR": "127.0.0.1", "HTTP_USER_AGENT": "Synthetic Browser 1"}

    check_first_sign_in(doc, Request())
    doc.refresh_from_db()
    assert doc.review == "pending" and not doc.invite_fingerprint and "same network" in doc.review_note

    other = get_user_model().objects.create_user(
        email="thirddoc@example.com", password=None, account_type="professional"
    )
    other.invite_fingerprint = "0" * 64
    other.save()
    check_first_sign_in(other, Request())
    other.refresh_from_db()
    assert other.review == "approved" and not other.invite_fingerprint  # another device: stays approved


def _approved_doctor(make_user, email="doc@example.com", profession="doctor"):
    doc = make_user(email, kind="professional")
    doc.profession, doc.first_name = profession, "Dr. Synthetic"
    doc.save()
    return doc


def test_each_profession_sees_its_own_focus_and_a_start_page_of_all_people(alice, make_user):
    doc = _approved_doctor(make_user)
    coach = _approved_doctor(make_user, "coach@example.com", "psychotherapist")
    owner = signed_in("alice@example.com")
    for email in ("doc@example.com", "coach@example.com"):
        owner.post(
            reverse("sharing:new"),
            {
                "role": "doctor",
                "kind": "account",
                "label": email,
                "email": email,
                "domains": ["activity", "sleep", "vitals"],
                "items": ["values", "normal"],
                "duration": "0",
                "consent": "on",
                "official_name": "Alice Example",
            },
        )
    claim_shares(doc)
    claim_shares(coach)
    doc_client, coach_client = Client(), Client()
    login(doc_client, "doc@example.com")
    login(coach_client, "coach@example.com")
    [s] = doc_client.get(reverse("care:index")).context["shares"]
    doc_page = doc_client.get(reverse("care:person", args=[s.pk])).context["shown"]["focus"]
    [s2] = coach_client.get(reverse("care:index")).context["shares"]
    coach_page = coach_client.get(reverse("care:person", args=[s2.pk])).context["shown"]["focus"]
    assert doc_page["key"] == "doctor" and coach_page["key"] == "psychotherapist"
    assert doc_page["rows"][0]["code"] == "loinc:40443-4" and coach_page["rows"][0]["code"] == "loinc:93832-4"
    assert [r["code"] for r in doc_page["rows"]] != [r["code"] for r in coach_page["rows"]]  # another order

    home = doc_client.get(reverse("home"))
    assert home.status_code == 200 and home.context["professional"]
    types = [w["type"] for w in home.context["widgets"]]
    # the doctor's start page (ADR-0157): what is new first, then the overview; "notes" only with KINDLY_PRO_ALERTS
    assert types[:3] == ["since", "messages", "overview"] and "notes" not in types
    html = home.content.decode()
    assert "Übersicht aller Personen" in html and reverse("care:person", args=[s.pk]) in html
    doc_client.post(reverse("home:add"), {"type": "person"})
    assert "person" in [w["type"] for w in doc_client.get(reverse("home")).context["widgets"]]
    assert (
        doc_client.post(reverse("home:add"), {"type": "quick_entry"}).status_code == 404
    )  # personal widgets only for persons


def test_a_professional_asks_for_a_focus_with_reasons_and_the_person_decides(alice, make_user):
    """ADR-0036: the professional composes, the person approves value by value."""
    from sharing.models import ShareRequest

    doc = _approved_doctor(make_user)
    owner = signed_in("alice@example.com")
    owner.post(
        reverse("sharing:new"),
        {
            "role": "doctor",
            "kind": "account",
            "label": "Doc",
            "email": "doc@example.com",
            "domains": ["activity"],
            "items": ["values"],
            "duration": "0",
            "consent": "on",
            "official_name": "Alice Example",
        },
    )
    claim_shares(doc)
    doc_client = Client()
    login(doc_client, "doc@example.com")
    [s] = doc_client.get(reverse("care:index")).context["shares"]
    url = reverse("care:focus", args=[s.pk])
    assert doc_client.get(url).status_code == 200

    # sleep is not shared yet: without a reason the request is refused
    page = doc_client.post(url, {"code_0": "loinc:93832-4", "code_1": "loinc:41950-7"})
    assert page.status_code == 200 and page.context["errors"] and not ShareRequest.objects.exists()
    doc_client.post(
        url,
        {
            "code_0": "loinc:93832-4",
            "reason_0": "Synthetic reason: sleep and pain",
            "code_1": "loinc:41950-7",
            "code_2": "kindly:cpap.ahi",
            "reason_2": "Synthetic: therapy",
        },
    )
    with subject_context(doc.subject_id):
        assert ShareRequest.objects.count() == 1

    # the professional cannot approve it themselves
    with subject_context(doc.subject_id), pytest.raises(ProgrammingError, match="permission denied"):
        with transaction.atomic(using="data"), connections["data"].cursor() as c:
            c.execute('UPDATE share SET focus = \'[{"code": "loinc:93832-4"}]\'::jsonb')

    assert [a["id"] for a in owner.get("/api/v1/sharing").json()["asked"]] == [s.pk] and my_shares(owner)[0]["asked"]
    assert b'id="app"' in owner.get(reverse("sharing:request", args=[s.pk])).content
    asked = owner.get(f"/api/v1/sharing/{s.pk}/request").json()
    rows = {r["code"]: r for r in asked["rows"]}
    assert rows["loinc:93832-4"]["opens"] and not rows["loinc:41950-7"]["opens"] and "Schlaf" in asked["opens"]
    assert rows["loinc:93832-4"]["reason"] == "Synthetic reason: sleep and pain"
    nothing = owner.post(
        f"/api/v1/sharing/{s.pk}/request", {"approve": True, "keep": []}, content_type="application/json"
    ).json()
    assert nothing["saved"] is False and nothing["said"][0]["level"] == "error"  # keep at least one, or decline

    # keep sleep and steps, not the CPAP value
    owner.post(
        reverse("sharing:request", args=[s.pk]), {"decision": "approve", "keep": ["loinc:93832-4", "loinc:41950-7"]}
    )
    with subject_context(alice.subject_id):
        share = Share.objects.get(pk=s.pk)
        assert not ShareRequest.objects.exists()
    assert share.domains == ["activity", "sleep"] and "breathing" not in share.domains
    assert [e["code"] for e in share.focus] == ["loinc:93832-4", "loinc:41950-7"]

    focus = doc_client.get(reverse("care:person", args=[s.pk])).context["shown"]["focus"]
    assert focus["agreed"] and focus["rows"][0]["code"] == "loinc:93832-4"
    assert focus["rows"][0]["reason"] == "Synthetic reason: sleep and pain"

    # a new request can be declined; the approved focus can be taken back
    doc_client.post(url, {"code_0": "kindly:cpap.ahi", "reason_0": "Synthetic: therapy"})
    owner.post(reverse("sharing:request", args=[s.pk]), {"decision": "decline"})
    with subject_context(alice.subject_id):
        assert not ShareRequest.objects.exists()
        assert "breathing" not in Share.objects.get(pk=s.pk).domains
    owner.post(reverse("sharing:focus_reset", args=[s.pk]))
    with subject_context(alice.subject_id):
        assert Share.objects.get(pk=s.pk).focus == []


def test_only_the_reading_professional_writes_a_request(alice, make_user):
    from sharing.models import ShareRequest

    doc = _approved_doctor(make_user)
    owner = signed_in("alice@example.com")
    owner.post(
        reverse("sharing:new"),
        {
            "role": "doctor",
            "kind": "account",
            "label": "Doc",
            "email": "doc@example.com",
            "domains": ["activity"],
            "items": ["values"],
            "duration": "0",
            "consent": "on",
            "official_name": "Alice Example",
        },
    )
    claim_shares(doc)
    with subject_context(alice.subject_id):
        share = Share.objects.get()
    with subject_context(alice.subject_id), pytest.raises(ProgrammingError):
        with transaction.atomic(using="data"):
            ShareRequest.objects.create(share_id=share.pk, focus=[{"code": "loinc:93832-4", "reason": ""}])
    with subject_context(doc.subject_id):
        ShareRequest.objects.create(share_id=share.pk, focus=[{"code": "loinc:93832-4", "reason": "x"}])
    other = _approved_doctor(make_user, "other@example.com")
    with subject_context(other.subject_id):
        assert not ShareRequest.objects.exists()
    # a personal account that receives a share cannot ask (professionals only)
    assert signed_in("alice@example.com").get(reverse("care:focus", args=[share.pk])).status_code == 404


def test_an_area_can_be_limited_to_chosen_values(alice, make_user):
    """ADR-0037: whole areas by default, single values on request; the
    database enforces it, raw data of a limited area stays hidden."""
    bob = make_user("bob@example.com", kind="professional")  # only professionals take shares (ADR-0153)
    bob.review = "approved"
    bob.save()
    owner = signed_in("alice@example.com")
    owner.post(
        reverse("sharing:new"),
        {
            "role": "doctor",
            "kind": "account",
            "label": "Bob",
            "email": "bob@example.com",
            "domains": ["activity"],
            "items": ["values", "sources"],
            "duration": "0",
            "consent": "on",
            "official_name": "Alice Example",
        },
    )
    claim_shares(bob)
    reader = signed_in("bob@example.com")
    [s] = reader.get(reverse("care:index")).context["shares"]
    whole = reader.get(reverse("care:person", args=[s.pk])).context["shown"]
    whole_codes = {v["code"] for v in whole["values"]}
    assert "loinc:41950-7" in whole_codes and len(whole_codes) > 1 and whole["sources"]

    # a limited area without a value is refused
    page = owner.post(
        reverse("sharing:edit", args=[s.pk]),
        {
            "label": "Bob",
            "role": "doctor",
            "domains": ["activity"],
            "items": ["values", "sources"],
            "limit_activity": "1",
        },
    )
    assert page.status_code == 302 and page.url == reverse("sharing:edit", args=[s.pk])  # back, with what is wrong
    refused = owner.put(
        f"/api/v1/sharing/{s.pk}",
        {
            "values": {
                "label": "Bob",
                "role": "doctor",
                "domains": ["activity"],
                "items": ["values"],
                "limit_activity": True,
            }
        },
        content_type="application/json",
    ).json()
    assert refused["saved"] is False and refused["page"]["form"]["errors"]
    kept = {a["key"]: a["limited"] for a in refused["page"]["scope"]}
    assert kept["activity"] is True and sum(kept.values()) == 1  # what was sent stays in the form
    owner.post(
        reverse("sharing:edit", args=[s.pk]),
        {
            "label": "Bob",
            "role": "doctor",
            "domains": ["activity"],
            "items": ["values", "sources"],
            "limit_activity": "1",
            "value_activity": ["loinc:41950-7"],
        },
    )
    limited = reader.get(reverse("care:person", args=[s.pk])).context["shown"]
    assert {v["code"] for v in limited["values"]} == {"loinc:41950-7"}
    assert not limited["sources"]  # the day summary holds other values too

    # the database itself, not only the page
    from health.models import Observation
    from sharing.context import viewing

    with subject_context(bob.subject_id), viewing(alice.subject_id):
        assert set(Observation.objects.values_list("concept_id", flat=True)) == {"loinc:41950-7"}


def test_a_focus_value_can_be_approved_alone(alice, make_user):
    from sharing.models import ShareRequest

    doc = _approved_doctor(make_user)
    owner = signed_in("alice@example.com")
    owner.post(
        reverse("sharing:new"),
        {
            "role": "doctor",
            "kind": "account",
            "label": "Doc",
            "email": "doc@example.com",
            "domains": ["activity"],
            "items": ["values"],
            "duration": "0",
            "consent": "on",
            "official_name": "Alice Example",
        },
    )
    claim_shares(doc)
    doc_client = Client()
    login(doc_client, "doc@example.com")
    [s] = doc_client.get(reverse("care:index")).context["shares"]
    doc_client.post(reverse("care:focus", args=[s.pk]), {"code_0": "loinc:93832-4", "reason_0": "Synthetic reason"})
    owner.post(
        reverse("sharing:request", args=[s.pk]),
        {"decision": "approve", "keep": ["loinc:93832-4"], "only": ["loinc:93832-4"]},
    )
    with subject_context(alice.subject_id):
        share = Share.objects.get(pk=s.pk)
        assert not ShareRequest.objects.exists()
    assert share.domains == ["activity", "sleep"] and share.limited_domains == ["sleep"]
    assert share.only_values == ["loinc:93832-4"]
    codes = {v["code"] for v in doc_client.get(reverse("care:person", args=[s.pk])).context["shown"]["values"]}
    assert "loinc:93832-4" in codes and not any(c.startswith("kindly:sleep.") for c in codes)
