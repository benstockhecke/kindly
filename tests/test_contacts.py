"""
Address book (ADR-0043): own contacts; approved professionals found in a
live search and linked; their changed details pointed out; contacts in the
crisis plan and as share recipients. All values synthetic.
"""

import pytest
from django.urls import reverse

from conftest import app_page, start_page
from contacts.models import Contact
from core.rls import subject_context
from test_sharing import signed_in

pytestmark = pytest.mark.django_db


@pytest.fixture
def alice(make_user):
    return make_user("alice@example.com")


@pytest.fixture
def doc(make_user):
    user = make_user("doc@example.com", kind="professional")
    user.profession, user.first_name = "psychotherapist", "Dr. Synthetic Weber"
    user.organisation, user.practice_phone, user.practice_address = "Praxis Synthetisch", "0123 456", "Musterstadt"
    user.listed = True  # chosen in the profile (opt-in)
    user.save()
    return user


@pytest.fixture
def client(alice):
    return signed_in("alice@example.com")


def contacts_of(user):
    with subject_context(user.subject_id):
        return list(Contact.objects.all())


def test_the_directory_finds_approved_listed_professionals_only(client, doc, make_user):
    results = client.get(reverse("contacts:search"), {"q": "Weber"}).json()["results"]
    assert [r["name"] for r in results] == ["Dr. Synthetic Weber"] and results[0][
        "organisation"
    ] == "Praxis Synthetisch"
    assert "subject_id" not in str(results) and "doc@example.com" not in str(results)  # no internal ids, no login
    assert client.get(reverse("contacts:search"), {"q": "We"}).json()["results"] == []  # three letters at least
    doc.listed = False
    doc.save()
    assert client.get(reverse("contacts:search"), {"q": "Weber"}).json()["results"] == []
    doc.listed, doc.review = True, "pending"
    doc.save()
    assert client.get(reverse("contacts:search"), {"q": "Weber"}).json()["results"] == []  # not yet approved
    person = make_user("bob@example.com")
    person.first_name = "Bob Weber"
    person.save()
    assert client.get(reverse("contacts:search"), {"q": "Weber"}).json()["results"] == []  # persons are never found


def test_the_directory_is_opt_in(client, make_user):
    other = make_user("other@example.com", kind="professional")
    other.first_name = "Dr. Synthetic Opt"
    other.save()
    assert other.listed is False
    assert client.get(reverse("contacts:search"), {"q": "Synthetic Opt"}).json()["results"] == []


def test_the_directory_search_is_limited(client, doc, monkeypatch):
    from contacts import views

    monkeypatch.setattr(views, "LIMITS", ((3, 600), (300, 86400)))
    answers = [client.get(reverse("contacts:search"), {"q": "Weber"}) for _ in range(4)]
    assert [a.status_code for a in answers] == [200, 200, 200, 429]
    assert answers[-1].json() == {"results": [], "limited": True}


def test_a_linked_professional_and_a_change_of_details(client, alice, doc):
    token = client.get(reverse("contacts:search"), {"q": "Weber"}).json()["results"][0]["token"]
    client.post(reverse("contacts:index"), {"action": "add", "professional": token, "role": "other", "name": "x"})
    [contact] = contacts_of(alice)
    assert contact.linked == doc.subject_id and contact.role == "psychotherapy" and contact.phone == "0123 456"
    doc.practice_phone = "0999 111"
    doc.save()
    assert '"kind": "contacts", "count": 1' in start_page(client)
    page = app_page(client, "contacts:index", "/api/v1/contacts")
    assert '"before": "0123 456", "after": "0999 111"' in page  # what changed, for the page to say
    client.post(reverse("contacts:index"), {"action": "seen", "id": contact.pk})
    assert '"kind": "contacts"' not in start_page(client)


def test_a_contact_only_for_me_in_the_crisis_plan_and_to_share_with(client, alice):
    client.post(
        reverse("contacts:index"),
        {
            "action": "add",
            "name": "Synthetic Friend",
            "phone": "0170 1",
            "email": "friend@example.com",
            "role": "private",
        },
    )
    [contact] = contacts_of(alice)
    assert contact.linked is None
    client.post(
        reverse("contacts:index"),
        {
            "action": "edit",
            "id": contact.pk,
            "name": "Synthetic Friend",
            "phone": "0170 1",
            "email": "friend@example.com",
            "role": "private",
            "in_crisis_plan": "on",
        },
    )
    assert "Synthetic Friend" in app_page(client, "mind:crisis", "/api/v1/mind/crisis")
    to_form = client.get(reverse("sharing:new"), {"contact": contact.pk})
    assert to_form.url == f"{reverse('sharing:new')}?role=friend&contact={contact.pk}"  # the contact's relation
    form = client.get("/api/v1/sharing/new", {"role": "friend", "contact": contact.pk}).json()["form"]["fields"]
    assert {f["name"]: f["value"] for f in form}["email"] == "friend@example.com"


def test_contacts_are_the_persons_own(client, alice, make_user):
    client.post(reverse("contacts:index"), {"action": "add", "name": "Synthetic Friend"})
    make_user("bob@example.com")
    bob = signed_in("bob@example.com")
    [contact] = contacts_of(alice)
    assert bob.post(reverse("contacts:index"), {"action": "delete", "id": contact.pk}).status_code == 404
    assert "Synthetic Friend" not in app_page(bob, "contacts:index", "/api/v1/contacts")


def test_the_address_book_over_the_api(client, alice, make_user):
    doc = make_user("weber@example.com", kind="professional")
    doc.first_name, doc.organisation, doc.profession = "Dr. Anna Weber", "Praxis am Markt", "psychotherapist"
    doc.review, doc.listed, doc.practice_phone = "approved", True, "0123 456"
    doc.save()

    def send(method, path, body=None, who=client):
        return getattr(who, method)(f"/api/v1/contacts{path}", body or {}, content_type="application/json")

    assert client.get("/api/v1/contacts/directory?q=We").json() == {"results": [], "limited": False}  # three letters
    [found] = client.get("/api/v1/contacts/directory?q=Weber").json()["results"]
    assert found["name"] == "Dr. Anna Weber" and found["token"] and "email" not in found  # business details only
    linked = send("post", "", {"professional": found["token"], "note": "Synthetic note"}).json()
    assert linked["saved"] is True
    assert send("post", "", {"professional": "forged"}).json()["saved"] is False  # only tokens the server gave
    assert send("post", "", {"name": " "}).json()["saved"] is False
    send("post", "", {"name": "Synthetic Friend", "phone": "0170 1", "role": "private"})
    book = client.get("/api/v1/contacts").json()
    [pro], [friend] = book["professional"], book["private"]
    assert pro["linked"] and pro["phone"] == "0123 456" and pro["profession"] and pro["note"] == "Synthetic note"
    assert (
        not friend["linked"]
        and friend["role"] == "private"
        and {r["key"] for r in book["roles"]} >= {"private", "other"}
    )
    # a linked contact keeps the account's details whatever is sent; an own one is changed
    send("put", f"/{pro['id']}", {"name": "Forged", "phone": "000", "role": pro["role"], "in_crisis_plan": True})
    send("put", f"/{friend['id']}", {"name": "Synthetic Friend", "phone": "0170 2", "role": "private"})
    book = client.get("/api/v1/contacts").json()
    assert book["professional"][0]["name"] == "Dr. Anna Weber" and book["professional"][0]["in_crisis_plan"] is True
    assert book["private"][0]["phone"] == "0170 2"
    # nobody else's contacts
    make_user("bob@example.com")
    bob = signed_in("bob@example.com")
    assert bob.get("/api/v1/contacts").json()["professional"] == []
    assert send("post", f"/{friend['id']}/delete", who=bob).status_code == 404
    assert send("put", f"/{friend['id']}", {"name": "x"}, who=bob).status_code == 404
    assert send("post", f"/{friend['id']}/explode").status_code == 422
    # unlinking keeps the details as an own entry; deleting removes
    send("post", f"/{pro['id']}/unlink")
    kept = client.get("/api/v1/contacts").json()["professional"][0]
    assert kept["linked"] is False and kept["name"] == "Dr. Anna Weber" and kept["phone"] == "0123 456"
    assert send("post", f"/{friend['id']}/delete").json()["saved"] is True
    assert client.get("/api/v1/contacts").json()["private"] == []
