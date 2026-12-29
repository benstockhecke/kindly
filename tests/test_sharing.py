"""
Sharing with trainers, doctors, partners ... (ADR-0014, section 2).

The database decides who reads whose data; these tests check that from the
pages down to plain SQL. All people and data are synthetic.
"""

from datetime import timedelta

import pytest
from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model
from django.db import ProgrammingError, connections, transaction
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from conftest import PASSWORD, db_role, login, my_shares, share_form
from core.rls import subject_context
from sharing.context import claim_shares, email_hmac, viewing
from sharing.models import DataTypeDomain, Share, ShareAccess
from sources.models import RawRecord

pytestmark = pytest.mark.django_db


def add_record(user, data_type, key="1"):
    with db_role("kindly_owner"), subject_context(user.subject_id):
        RawRecord.objects.create(
            subject_id=user.subject_id,
            source="demo",
            external_account_id="demo-acc",
            data_type=data_type,
            source_key=key,
            payload={"synthetic": True},
            payload_sha256="0" * 64,
            occurred_at=timezone.now(),
            first_seen_at=timezone.now(),
            last_seen_at=timezone.now(),
        )


def signed_in(email):
    client = Client()
    login(client, email)
    client.post(reverse("account_reauthenticate"), {"password": PASSWORD})
    return client


def share(
    client,
    email,
    domains,
    *,
    role="trainer",
    duration="90",
    label="Synthetic Person",
    consent=True,
    items=("values", "sources"),
):
    data = {
        "label": label,
        "email": email,
        "role": role,
        "domains": domains,
        "duration": duration,
        "kind": "account",
        "items": list(items),
        "official_name": "Alice Example",
    }
    if consent:
        data["consent"] = "on"
    return client.post(reverse("sharing:new"), data)


@pytest.fixture
def alice(make_user):
    user = make_user("alice@example.com")
    add_record(user, "workouts", "w1")  # training
    add_record(user, "steps", "s1")  # activity
    return user


@pytest.fixture
def bob(make_user):
    """A professional account: only professionals take shares to an account (ADR-0153)."""
    user = make_user("bob@example.com", kind="professional")
    user.review = "approved"
    user.save()
    return user


def visible_to(user, grantor=None):
    """Raw records the user's session sees, optionally in the viewing context."""
    with subject_context(user.subject_id):
        if grantor is None:
            return sorted(RawRecord.objects.values_list("data_type", flat=True))
        with viewing(grantor.subject_id):
            return sorted(RawRecord.objects.filter(subject_id=grantor.subject_id).values_list("data_type", flat=True))


# --- Areas --------------------------------------------------------------------------------


def test_every_data_type_of_every_source_has_areas():
    from health.manual import DIARY_NOTE
    from sources import registry

    for adapter in registry.all_adapters():
        for data_type in adapter.data_types.values():
            if (adapter.source, data_type.name) in (
                ("kindly", DIARY_NOTE),
                ("kindly", "q_items"),
                ("kindly", "checkup_done"),
            ):
                # diary notes, single answers, check-ups done: never shared (ADR-0041, ADR-0050, ADR-0068)
                assert not data_type.domains
                continue
            assert data_type.domains, (adapter.source, data_type.name)
    assert DataTypeDomain.objects.filter(source="demo", data_type="workouts", domain="training").exists()
    assert DataTypeDomain.objects.filter(source="resmed", data_type="daily", domain="sleep").exists()


# --- Reading shared data ----------------------------------------------------------------------


def test_only_shared_areas_are_readable_and_only_in_the_viewing_context(alice, bob):
    alice_client = signed_in("alice@example.com")
    assert share(alice_client, "bob@example.com", ["training"]).status_code == 302
    assert visible_to(bob, grantor=alice) == []  # not until Bob signs in (claims it)
    claim_shares(bob)
    assert visible_to(bob) == []  # outside the context: only own data (none)
    assert visible_to(bob, grantor=alice) == ["workouts"]  # training, not the steps


def test_outside_the_context_own_queries_never_include_shared_rows(alice, bob):
    add_record(bob, "steps", "b1")
    share(signed_in("alice@example.com"), "bob@example.com", ["training", "activity"])
    claim_shares(bob)
    assert visible_to(bob, grantor=alice) == ["steps", "workouts"]
    assert visible_to(bob) == ["steps"]  # bob's own only
    from accounts.data import export_user_data

    with subject_context(bob.subject_id):
        exported = export_user_data(bob)
    assert [r["source_key"] for r in exported["raw_records"]] == ["b1"]


def test_without_a_share_the_context_shows_nothing(alice, make_user):
    carol = make_user("carol@example.com")
    assert visible_to(carol, grantor=alice) == []


def test_ended_and_expired_shares_show_nothing(alice, bob):
    alice_client = signed_in("alice@example.com")
    share(alice_client, "bob@example.com", ["training"])
    claim_shares(bob)
    assert visible_to(bob, grantor=alice) == ["workouts"]
    with subject_context(alice.subject_id):
        s = Share.objects.get()
    alice_client.post(reverse("sharing:revoke", args=[s.pk]))
    assert visible_to(bob, grantor=alice) == []

    share(alice_client, "bob@example.com", ["training"])
    claim_shares(bob)
    assert visible_to(bob, grantor=alice) == ["workouts"]
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        Share.objects.filter(revoked_at__isnull=True).update(valid_until=timezone.now() - timedelta(minutes=1))
    assert visible_to(bob, grantor=alice) == []


def test_the_reading_person_cannot_widen_a_share(alice, bob):
    share(signed_in("alice@example.com"), "bob@example.com", ["training"])
    claim_shares(bob)
    with subject_context(bob.subject_id):
        with pytest.raises(ProgrammingError, match="permission denied"):
            with transaction.atomic(using="data"), connections["data"].cursor() as cursor:
                cursor.execute("UPDATE share SET domains = ARRAY['training','activity','sleep']")
    with subject_context(alice.subject_id):
        assert Share.objects.get().domains == ["training"]


def test_the_reading_person_cannot_write_or_delete_shared_data(alice, bob):
    share(signed_in("alice@example.com"), "bob@example.com", ["training"])
    claim_shares(bob)
    with subject_context(bob.subject_id), viewing(alice.subject_id):
        # Deleting is allowed for own rows only (policy): nothing happens.
        assert RawRecord.objects.filter(subject_id=alice.subject_id).delete()[0] == 0
        # Changing raw data is not allowed for the web process at all.
        with pytest.raises(ProgrammingError, match="permission denied"):
            with transaction.atomic(using="data"):
                RawRecord.objects.filter(subject_id=alice.subject_id).update(payload={"changed": True})
    assert visible_to(bob, grantor=alice) == ["workouts"]


# --- Who the reading person is ------------------------------------------------------------------


def test_share_waits_for_an_account_and_is_claimed_on_sign_in(alice, make_user):
    alice_client = signed_in("alice@example.com")
    response = share(alice_client, "dora@example.com", ["training"])
    assert response.status_code == 302
    with subject_context(alice.subject_id):
        pending = Share.objects.get()
    assert pending.grantee_id is None and pending.grantee_hmac == email_hmac("dora@example.com")
    # ADR-0033: kindly invites her; the mail holds no health data, only who and the link
    from django.core import mail

    [invitation] = [m for m in mail.outbox if "dora@example.com" in m.to]
    assert "Synthetic" not in invitation.body and "workouts" not in invitation.body
    assert "Alice Example" in invitation.body  # the full name tells whose invitation it is (ADR-0040)
    dora = get_user_model().objects.get(email="dora@example.com")
    assert not dora.has_usable_password() and visible_to(dora, grantor=alice) == []  # not before she proves the address
    dora.set_password(PASSWORD)  # what following the invitation link does
    dora.save()
    EmailAddress.objects.filter(user=dora).update(verified=True)
    login(Client(), "dora@example.com")
    assert visible_to(dora, grantor=alice) == ["workouts"]


def test_unconfirmed_address_does_not_claim(alice, make_user):
    share(signed_in("alice@example.com"), "eve@example.com", ["training"])
    eve = get_user_model().objects.get(email="eve@example.com")  # invited, address not yet confirmed
    assert claim_shares(eve) == 0
    assert visible_to(eve, grantor=alice) == []


def test_the_answer_does_not_reveal_whether_an_account_exists(alice, bob):
    alice_client = signed_in("alice@example.com")
    known = share(alice_client, "bob@example.com", ["training"], label="One")
    unknown = share(alice_client, "nobody@example.com", ["training"], label="Two")
    assert known.status_code == unknown.status_code == 302 and known.url == unknown.url
    # Until the person signs in themselves, both look the same to Alice.
    assert [s["who"] for s in my_shares(alice_client)] == ["", ""]
    login(Client(), "bob@example.com")
    assert sorted(bool(s["who"]) for s in my_shares(alice_client)) == [False, True]  # only the one who signed in


def test_no_sharing_with_oneself_and_consent_and_duration_required(alice):
    alice_client = signed_in("alice@example.com")
    for refused in (
        share(alice_client, "alice@example.com", ["training"]),
        share(alice_client, "bob@example.com", ["training"], consent=False),
        share(alice_client, "bob@example.com", ["training"], duration=""),
    ):
        assert refused.status_code == 302 and refused.url.startswith(reverse("sharing:new"))  # back to the form
    # the app is told at the fields what is wrong
    values = {
        "role": "doctor",
        "kind": "account",
        "label": "X",
        "official_name": "Alice Example",
        "domains": ["training"],
    }
    told = alice_client.post(
        "/api/v1/sharing/new?role=doctor",
        {"values": {**values, "items": ["values"], "email": "alice@example.com", "duration": ""}},
        content_type="application/json",
    ).json()
    errors = {f["name"]: f["errors"] for f in told["page"]["form"]["fields"] if f["errors"]}
    assert told["made"] == "" and set(errors) == {"email", "duration", "consent"}
    with subject_context(alice.subject_id):
        assert not Share.objects.exists()


def test_creating_a_share_needs_a_fresh_login(alice):
    client = Client()
    login(client, "alice@example.com")
    response = share(client, "bob@example.com", ["training"])
    assert response.url.startswith(reverse("account_reauthenticate"))


def test_admin_accounts_neither_receive_nor_reach_sharing(alice, make_user, totp_for):
    admin = make_user("admin@example.com", staff=True)
    share(signed_in("alice@example.com"), "admin@example.com", ["training"])
    with subject_context(alice.subject_id):
        assert Share.objects.get().grantee_id is None
    code, _ = totp_for(admin)
    client = Client()
    login(client, "admin@example.com")
    client.post(reverse("mfa_authenticate"), {"code": code()})
    assert client.get(reverse("sharing:index")).url == reverse("administration:index")


# --- Pages ---------------------------------------------------------------------------------------


def test_reading_person_sees_the_data_and_the_sharer_sees_when(alice, bob):
    alice_client = signed_in("alice@example.com")
    share(alice_client, "bob@example.com", ["training"], role="trainer")
    bob_client = signed_in("bob@example.com")
    index = bob_client.get(reverse("care:index"))
    [received] = index.context["shares"]
    assert received.person["email"] == "alice@example.com"
    page = bob_client.get(reverse("care:person", args=[received.pk]))
    assert page.status_code == 200
    assert [r["data_type"] for r in page.context["shown"]["sources"]] == ["workouts"]
    mine = my_shares(alice_client)
    assert mine[0]["last_looked"] and mine[0]["who"]


def test_others_cannot_open_a_share(alice, bob, make_user):
    share(signed_in("alice@example.com"), "bob@example.com", ["training"])
    with subject_context(alice.subject_id):
        s = Share.objects.get()
    make_user("carol@example.com")
    assert signed_in("carol@example.com").get(reverse("care:person", args=[s.pk])).status_code == 404


def test_reading_person_can_stop_receiving(alice, bob):
    share(signed_in("alice@example.com"), "bob@example.com", ["training"])
    bob_client = signed_in("bob@example.com")
    [received] = bob_client.get(reverse("care:index")).context["shares"]
    bob_client.post(reverse("care:end", args=[received.pk]))
    assert visible_to(bob, grantor=alice) == []


def test_role_suggests_areas():
    from sharing.domains import ROLES

    assert ROLES["doctor"][1] == ["sleep", "breathing", "vitals", "body", "lab", "medication"]


def test_deleting_the_sharer_removes_the_shares(alice, bob):
    from accounts.data import delete_account

    share(signed_in("alice@example.com"), "bob@example.com", ["training"])
    delete_account(alice)
    with db_role("kindly_owner"), subject_context(bob.subject_id):
        assert not Share.objects.exists()
        assert not ShareAccess.objects.exists()


def test_export_lists_own_shares_without_the_other_person(alice, bob):
    from accounts.data import export_user_data

    share(signed_in("alice@example.com"), "bob@example.com", ["training"], label="Coach")
    claim_shares(bob)
    with subject_context(alice.subject_id):
        exported = export_user_data(alice)
    assert exported["shares"][0]["label"] == "Coach" and "grantee" not in exported["shares"][0]
    with subject_context(bob.subject_id):
        assert export_user_data(bob)["shared_with_me"][0]["domains"] == ["training"]


def test_each_permission_box_stands_next_to_its_own_text(make_user):
    """UXP-04: "suggest plans" and "power of attorney" were easy to mix up; the latter gives everything."""
    make_user("box@example.com")
    form = share_form(signed_in("box@example.com"), "doctor")["by_name"]
    assert "proxy" not in form  # acting for a person: never for professionals (ADR-0153)
    # the box comes with its own label and text; the app sets them next to each other (features/sharing)
    assert form["suggest_plan"]["kind"] == "checkbox" and "vorschl" in form["suggest_plan"]["label"].lower()
    assert (
        "Vorschlag" in form["suggest_plan"]["help"]
        and "proxy" in share_form(signed_in("box@example.com"), "relative")["by_name"]
    )


def test_the_api_of_sharing_needs_a_fresh_sign_in_like_the_pages(alice, bob):
    """ADR-0162 (addendum 2026-12-12): what changes who sees what is refused with 401 when the password was not
    confirmed lately; the app then loads its page again, and the page asks for it."""
    from sharing.models import Share

    owner = signed_in("alice@example.com")
    share(owner, "bob@example.com", ["training"])
    with subject_context(alice.subject_id):
        s = Share.objects.get()
    stale = Client()
    login(stale, "alice@example.com")  # signed in, the password not confirmed again
    assert stale.get(reverse("sharing:new")).url.startswith(reverse("account_reauthenticate"))  # the page asks
    calls = [
        ("get", "/api/v1/sharing/new?role=doctor", None),
        ("post", "/api/v1/sharing/new?role=doctor", {"values": {}}),
        ("get", f"/api/v1/sharing/{s.pk}/edit", None),
        ("put", f"/api/v1/sharing/{s.pk}", {"values": {}}),
        ("post", f"/api/v1/sharing/{s.pk}/end", None),
        ("post", f"/api/v1/sharing/{s.pk}/team", None),
        ("delete", f"/api/v1/sharing/{s.pk}/focus", None),
        ("get", f"/api/v1/sharing/{s.pk}/request", None),
        ("post", f"/api/v1/sharing/{s.pk}/request", {"approve": False}),
    ]
    for method, path, body in calls:
        send = getattr(stale, method)
        answer = send(path) if body is None else send(path, body, content_type="application/json")
        assert answer.status_code == 401, (method, path)
    with subject_context(alice.subject_id):
        assert Share.objects.get().revoked_at is None  # nothing happened
    assert stale.get("/api/v1/sharing").status_code == 200  # looking at one's shares needs no fresh sign-in
    ended = owner.post(f"/api/v1/sharing/{s.pk}/end").json()
    assert ended["saved"] and "beendet" in ended["said"][0]["text"]
    with subject_context(alice.subject_id):
        assert Share.objects.get().revoked_at is not None
    assert owner.post(f"/api/v1/sharing/{s.pk}/end").status_code == 404  # no open share any more
