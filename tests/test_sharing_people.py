"""
People close to each other do not follow each other's data (ADR-0153; request, 2026-12-10: shares to accounts go to
professionals only; people close to the person get a guest link for a day or a week; shares between personal
accounts are impossible. All people and data are synthetic.
"""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from conftest import db_role, share_form
from core.rls import ensure_subject, subject_context
from sharing.context import claim_shares, email_hmac
from sharing.models import ACCOUNT, LINK, Share
from test_sharing import signed_in

pytestmark = pytest.mark.django_db


def _shares(user):
    with db_role("kindly_owner"), subject_context(user.subject_id):
        return list(Share.objects.filter(subject_id=user.subject_id))


def _form(role, **extra):
    data = {
        "label": "Synthetic",
        "role": role,
        "domains": ["activity"],
        "items": ["values"],
        "official_name": "Alice A",
        "consent": "on",
    }
    data.update(extra)
    return data


def test_people_close_to_the_person_get_a_short_link_only(make_user):
    me = make_user("alice@example.com")
    alice = signed_in("alice@example.com")
    form = share_form(alice, "friend")["by_name"]
    assert [c["value"] for c in form["kind"]["choices"]] == [LINK] and form["kind"]["value"] == LINK
    assert [c["value"] for c in form["link_duration"]["choices"]] == ["1", "7"] and "link_until" not in form
    refused = alice.post(
        reverse("sharing:new") + "?role=friend", _form("friend", kind=ACCOUNT, email="bob@example.com", duration="90")
    )
    assert refused.status_code == 302 and not _shares(me)
    month = alice.post(reverse("sharing:new") + "?role=friend", _form("friend", kind=LINK, link_duration="30"))
    assert month.status_code == 302 and not _shares(me)
    alice.post(reverse("sharing:new") + "?role=friend", _form("friend", kind=LINK, link_duration="7"))
    [link] = _shares(me)
    assert link.kind == LINK and link.valid_until <= timezone.now() + timedelta(days=7, minutes=1)


def test_professionals_keep_long_links(make_user):
    me = make_user("alice@example.com")
    alice = signed_in("alice@example.com")
    alice.post(reverse("sharing:new") + "?role=doctor", _form("doctor", kind=LINK, link_duration="30"))
    [link] = _shares(me)
    assert link.valid_until > timezone.now() + timedelta(days=29)


def test_a_personal_account_never_takes_a_share(make_user):
    alice = make_user("alice@example.com")
    bob = make_user("bob@example.com")
    ensure_subject(alice.subject_id)
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        Share.objects.create(
            subject_id=alice.subject_id,
            grantee_hmac=email_hmac("bob@example.com"),
            role="doctor",
            label="Synthetic",
            domains=["activity"],
            items=["values"],
            consent_version="x",
        )
    assert claim_shares(bob) == 0
    pro = make_user("pro@example.com", kind="professional")
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        Share.objects.create(
            subject_id=alice.subject_id,
            grantee_hmac=email_hmac("pro@example.com"),
            role="doctor",
            label="Synthetic",
            domains=["activity"],
            items=["values"],
            consent_version="x",
        )
    assert claim_shares(pro) == 1


def test_shares_between_people_are_impossible_in_the_database(make_user):
    from django.db import IntegrityError, transaction

    alice, bob = make_user("alice@example.com"), make_user("bob@example.com")
    for u in (alice, bob):
        ensure_subject(u.subject_id)
    common = {
        "subject_id": alice.subject_id,
        "label": "Synthetic",
        "domains": ["activity"],
        "items": ["values"],
        "consent_version": "x",
    }
    now = timezone.now()
    refused = [
        {"grantee_id": bob.subject_id, "role": "partner"},
        {"kind": LINK, "role": "friend", "valid_until": now + timedelta(days=30), "token_hash": "a" * 64},
        {"kind": LINK, "role": "relative", "valid_until": now + timedelta(days=1), "token_hash": "b" * 64},
    ]
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        for extra in refused:
            with pytest.raises(IntegrityError), transaction.atomic(using="data"):
                Share.objects.create(**common, **extra)
        Share.objects.create(
            kind=LINK, role="friend", valid_until=now + timedelta(days=7), token_hash="c" * 64, **common
        )


def test_the_migration_ends_what_was_shared_between_people_once(make_user):
    import importlib

    from django.db import connections

    migration = importlib.import_module("sharing.migrations.0027_no_sharing_between_people")
    alice, bob = make_user("alice@example.com"), make_user("bob@example.com")
    pro = make_user("pro@example.com", kind="professional")
    for u in (alice, bob, pro):
        ensure_subject(u.subject_id)
    common = {
        "subject_id": alice.subject_id,
        "label": "Synthetic",
        "domains": ["activity"],
        "items": ["values"],
        "consent_version": "x",
    }
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        doctor_to_bob = Share.objects.create(grantee_id=bob.subject_id, role="doctor", **common)
        to_pro = Share.objects.create(grantee_id=pro.subject_id, role="doctor", **common)
        doctor_link = Share.objects.create(
            kind=LINK, role="doctor", token_hash="b" * 64, valid_until=timezone.now() + timedelta(days=60), **common
        )

    people = [str(alice.subject_id), str(bob.subject_id)]
    with db_role("kindly_owner"), subject_context(alice.subject_id), connections["data"].cursor() as cursor:
        migration.statements(cursor, people)  # what the migration runs, here within the person's rows
        migration.statements(cursor, people)  # once is enough; again changes nothing
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        state = {s.pk: s for s in Share.objects.all()}
    assert state[doctor_to_bob.pk].revoked_at is not None  # a personal account took it
    assert state[to_pro.pk].revoked_at is None
    assert state[doctor_link.pk].valid_until > timezone.now() + timedelta(days=59)  # professionals keep their time


# --- The relative account for caring relatives (ADR-0153, step 2) ------------------------------------------------


def test_a_caring_relative_gets_a_relative_account_and_sees_the_person(make_user):
    from django.contrib.auth import get_user_model

    me = make_user("alice@example.com")
    alice = signed_in("alice@example.com")
    form = share_form(alice, "relative")["by_name"]
    assert [c["value"] for c in form["kind"]["choices"]] == [ACCOUNT] and "proxy" in form
    assert "proxy" not in share_form(alice, "doctor")["by_name"]
    alice.post(
        reverse("sharing:new") + "?role=relative",
        _form("relative", kind=ACCOUNT, email="carer@example.com", duration="0", proxy="on"),
    )
    carer = get_user_model().objects.get(email="carer@example.com")
    assert carer.account_type == "relative" and carer.is_relative and carer.accompanies and not carer.is_professional
    [share] = _shares(me)
    assert "proxy" in share.items
    # a professional or a personal account with another address does not take it; the relative account does
    from allauth.account.models import EmailAddress

    EmailAddress.objects.filter(user=carer).update(verified=True)
    assert claim_shares(carer) == 1


def test_a_relative_account_has_no_data_of_its_own_and_acts_only_when_allowed(make_user):
    from test_practice_proxy import _share

    alice = make_user("alice@example.com")
    carer = make_user("carer@example.com", kind="relative")
    pro = make_user("pro@example.com", kind="professional")
    share = _share(alice, carer, items=("values", "proxy"), role="relative")
    client = signed_in("carer@example.com")
    page = client.get(reverse("care:index")).content.decode()
    assert "Menschen, die ich pflege" in page and reverse("care:act", args=[share.pk]) in page
    assert client.get(reverse("health:index")).status_code == 302  # no area of its own
    assert client.get(reverse("care:messages")).status_code == 404  # no messages with the person (ADR-0153)
    assert reverse("care:messages") not in page
    assert client.post(reverse("care:act", args=[share.pk])).status_code == 302
    assert "Du handelst für" in client.get(reverse("home")).content.decode()
    # a professional never acts for a person, even with the permission
    pro_share = _share(alice, pro, items=("values", "proxy"), role="doctor")
    assert signed_in("pro@example.com").post(reverse("care:act", args=[pro_share.pk])).status_code == 404
