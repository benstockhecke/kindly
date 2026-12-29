"""
Practices and teams, acting for someone else (ADR-0057). All values
synthetic.
"""

import pytest
from django.urls import reverse

from accounts.models import Practice, PracticeMember, SecurityEvent
from conftest import my_shares
from core.rls import subject_context
from meds.models import Medication
from sharing.models import Share
from test_sharing import signed_in

pytestmark = pytest.mark.django_db


def _pro(make_user, email, name):
    user = make_user(email, kind="professional")
    user.profession, user.first_name, user.review = "doctor", name, "approved"
    user.save()
    return user


@pytest.fixture
def alice(make_user):
    return make_user("alice@example.com")


def _share(owner, grantee, items=("values",), role="doctor", domains=("sleep",)):
    from conftest import db_role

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
        )


def test_a_practice_and_sharing_with_the_team(make_user, alice):
    doc = _pro(make_user, "doc@example.com", "Dr. Synthetic A")
    colleague = _pro(make_user, "col@example.com", "Dr. Synthetic B")
    doc_client = signed_in("doc@example.com")
    doc_client.post(reverse("practice"), {"action": "create", "name": "Synthetic practice"})
    doc_client.post(reverse("practice"), {"action": "invite", "email": "col@example.com"})
    assert not PracticeMember.objects.get(user=colleague).accepted
    signed_in("col@example.com").post(reverse("practice"), {"action": "accept"})
    assert Practice.objects.get().members.filter(accepted=True).count() == 2
    share = _share(alice, doc)
    client = signed_in("alice@example.com")
    assert my_shares(client)[0]["team"] == ["Dr. Synthetic B"]  # the colleague not shared with yet
    client.post(reverse("sharing:team", args=[share.pk]))
    with subject_context(alice.subject_id):
        copy = Share.objects.get(grantee_id=colleague.subject_id)
    assert copy.domains == ["sleep"] and copy.revoked_at is None
    assert all(s["team"] == [] for s in my_shares(client))
    again = client.post(f"/api/v1/sharing/{share.pk}/team").json()
    assert again["saved"] and again["said"] == []  # nobody left to add


def test_acting_for_someone(make_user, alice):
    bob = make_user("bob@example.com", kind="relative")  # only a relative account acts for a person (ADR-0153)
    share = _share(alice, bob, items=("values", "proxy"), role="relative")
    bob_client = signed_in("bob@example.com")
    assert "Für" in bob_client.get(reverse("care:index")).content.decode()
    bob_client.post(reverse("care:act", args=[share.pk]))
    page = bob_client.get(reverse("home")).content.decode()
    assert "Du handelst für" in page
    bob_client.post(
        reverse("meds:index"), {"action": "add", "name": "Synthetamol", "form": "tablet", "time": ["08:00"]}
    )
    with subject_context(alice.subject_id):
        assert Medication.objects.filter(subject_id=alice.subject_id).count() == 1  # entered for alice
    with subject_context(bob.subject_id):
        assert not Medication.objects.filter(subject_id=bob.subject_id).exists()
    # account, sharing and sources pages stay closed
    assert bob_client.get(reverse("sharing:index")).url == reverse("home")
    assert bob_client.get(reverse("personal_settings")).url == reverse("home")
    assert bob_client.get(reverse("export_data")).url == reverse("home")
    bob.refresh_from_db()
    assert bob.subject_id != alice.subject_id  # the account itself never changed
    assert SecurityEvent.objects.filter(user=alice, kind="proxy_started", actor=bob).exists()
    bob_client.post(reverse("proxy_end"))
    assert "Du handelst für" not in bob_client.get(reverse("home")).content.decode()


def test_acting_ends_with_the_share(make_user, alice):
    from django.utils import timezone

    from conftest import db_role

    bob = make_user("bob@example.com", kind="relative")  # only a relative account acts for a person (ADR-0153)
    share = _share(alice, bob, items=("proxy",), role="relative")
    bob_client = signed_in("bob@example.com")
    bob_client.post(reverse("care:act", args=[share.pk]))
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        Share.objects.filter(pk=share.pk).update(revoked_at=timezone.now())
    assert "Du handelst für" not in bob_client.get(reverse("home")).content.decode()


def test_no_proxy_without_the_permission(make_user, alice):
    bob = make_user("bob@example.com", kind="relative")  # only a relative account acts for a person (ADR-0153)
    share = _share(alice, bob, items=("values",), role="relative")
    assert signed_in("bob@example.com").post(reverse("care:act", args=[share.pk])).status_code == 404


def test_professionals_stay_out_of_the_new_personal_pages(make_user):
    _pro(make_user, "doc@example.com", "Dr. Synthetic")
    client = signed_in("doc@example.com")
    for name in ("meds:index", "careplan:index", "goals:index", "reminders:index", "folder"):
        assert client.get(reverse(name)).url == reverse("home"), name
