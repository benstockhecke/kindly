"""Messages between a person and a professional, and the notification settings (ADR-0149). Synthetic data."""

import pytest
from django.core import mail
from django.db import DatabaseError, transaction
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from conftest import db_role, login
from core.rls import subject_context

pytestmark = pytest.mark.django_db(databases=["default", "data"])


@pytest.fixture
def alice(make_user):
    return make_user("alice@example.com")


@pytest.fixture
def doc(make_user):
    user = make_user("doc@example.com", kind="professional")
    user.profession, user.first_name, user.review = "doctor", "Dr. Synthetic", "approved"
    user.save()
    return user


def share(alice, doc, role="doctor"):
    from sharing.models import Share

    with db_role("kindly_owner"), subject_context(alice.subject_id):
        return Share.objects.create(
            subject_id=alice.subject_id,
            grantee_id=doc.subject_id,
            grantee_hmac="0" * 64,
            label="Synthetic",
            role=role,
            domains=["lab"],
            items=[],
            consent_version="share-consent/1",
        )


def signed_in(email):
    client = Client()
    login(client, email)
    return client


def test_a_conversation_both_ways(alice, doc):
    s = share(alice, doc)
    person, pro = signed_in("alice@example.com"), signed_in("doc@example.com")
    mail.outbox.clear()
    person.post(reverse("sharing:message_thread", args=[s.pk]), {"text": "Synthetic question about sleep"})
    assert [m.to for m in mail.outbox] == [["doc@example.com"]]
    assert "Synthetic" not in mail.outbox[0].body and "sleep" not in mail.outbox[0].subject + mail.outbox[0].body
    assert "1" in pro.get(reverse("care:messages")).content.decode()  # unread
    page = pro.get(reverse("care:message_thread", args=[s.pk])).content.decode()
    assert "Synthetic question about sleep" in page
    pro.post(reverse("care:message_thread", args=[s.pk]), {"text": "Synthetic answer"})
    assert b'id="app"' in person.get(reverse("sharing:message_thread", args=[s.pk])).content
    listed = person.get("/api/v1/sharing/messages").json()
    assert listed["talks"][0]["unread"] == 1 and "Synthetic answer" in listed["talks"][0]["last"]
    assert "Nicht für Notfälle" in listed["help"]  # not a way for emergencies (the numbers: KINDLY_CRISIS_HINTS)
    talk = person.get(f"/api/v1/sharing/messages/{s.pk}").json()
    assert [(i["mine"], i["text"], i["read"]) for i in talk["items"]] == [
        (True, "Synthetic question about sleep", True),  # her message was read
        (False, "Synthetic answer", False),
    ]
    assert talk["state"] == "open" and person.get("/api/v1/sharing/messages").json()["talks"][0]["unread"] == 0
    sent = person.post(f"/api/v1/sharing/messages/{s.pk}", {"text": "  "}, content_type="application/json").json()
    assert sent["saved"] is False and sent["said"][0]["level"] == "error"  # nothing to send
    assert pro.get(f"/api/v1/sharing/messages/{s.pk}").status_code == 302  # the person's side only: sent away
    from sharing.models import Message

    with subject_context(alice.subject_id):
        stored = list(Message.objects.values_list("box", flat=True))
    assert len(stored) == 2 and all("Synthetic" not in str(b) for b in stored)  # encrypted


def test_one_mail_until_read_and_daily_and_off(alice, doc):
    from sharing import messages as M

    s = share(alice, doc)
    person, pro = signed_in("alice@example.com"), signed_in("doc@example.com")
    mail.outbox.clear()
    for n in range(3):
        person.post(reverse("sharing:message_thread", args=[s.pk]), {"text": f"Synthetic {n}"})
    assert len(mail.outbox) == 1  # a lively conversation does not fill the inbox
    pro.get(reverse("care:message_thread", args=[s.pk]))  # read
    person.post(reverse("sharing:message_thread", args=[s.pk]), {"text": "Synthetic again"})
    assert len(mail.outbox) == 2
    # daily: collected for the evening
    doc.message_mail = "daily"
    doc.message_mail_pending = None
    doc.save()
    mail.outbox.clear()
    person.post(reverse("sharing:message_thread", args=[s.pk]), {"text": "Synthetic later"})
    assert not mail.outbox
    morning = timezone.localtime().replace(hour=9)
    evening = timezone.localtime().replace(hour=19)
    assert M.send_daily(morning) == 0 and M.send_daily(evening) == 1 and M.send_daily(evening) == 0
    # off
    pro.post(reverse("notification_settings"), {"message_mail": "off"})
    doc.refresh_from_db()
    assert doc.message_mail == "off"
    pro.get(reverse("care:messages"))
    mail.outbox.clear()
    person.post(reverse("sharing:message_thread", args=[s.pk]), {"text": "Synthetic quiet"})
    assert not mail.outbox


def test_only_with_professionals_and_while_the_share_lasts(alice, doc, make_user):
    from sharing.models import Message

    carer = make_user("bob@example.com", kind="relative")
    with_friend = share(alice, carer, role="relative")  # a caring relative writes no messages (ADR-0153)
    person = signed_in("alice@example.com")
    assert person.get(reverse("sharing:message_thread", args=[with_friend.pk])).status_code == 404
    s = share(alice, doc)
    person.post(reverse("sharing:message_thread", args=[s.pk]), {"text": "Synthetic before"})
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        assert type(s).objects.filter(pk=s.pk).update(revoked_at=timezone.now()) == 1
    pro = signed_in("doc@example.com")
    assert pro.get(reverse("care:message_thread", args=[s.pk])).status_code == 404
    talk = person.get(f"/api/v1/sharing/messages/{s.pk}").json()
    assert talk["items"][0]["text"] == "Synthetic before" and talk["state"] == "ended"  # readable, not continued
    closed = person.post(
        f"/api/v1/sharing/messages/{s.pk}", {"text": "Synthetic after"}, content_type="application/json"
    )
    assert closed.json()["saved"] is False and len(person.get(f"/api/v1/sharing/messages/{s.pk}").json()["items"]) == 1
    assert person.get(f"/api/v1/sharing/messages/{with_friend.pk}").status_code == 404
    # the database refuses the professional too, not only the page
    from sharing import messages as M

    with subject_context(doc.subject_id):
        assert not Message.objects.filter(share_id=s.pk).exists()
        with pytest.raises(DatabaseError), transaction.atomic(using="data"):
            m = Message(subject_id=alice.subject_id, share_id=s.pk, sender="grantee", box={})
            m.box = {"ct": "x"}
            m.save()
    assert M.unread_for_professional(doc.subject_id) == 0


def test_the_person_can_switch_messages_off(alice, doc):
    s = share(alice, doc)
    person, pro = signed_in("alice@example.com"), signed_in("doc@example.com")
    person.post(reverse("sharing:message_switch", args=[s.pk]), {"messages": "off"})
    pro.post(reverse("care:message_thread", args=[s.pk]), {"text": "Synthetic"})
    from sharing.models import Message

    with subject_context(alice.subject_id):
        assert not Message.objects.exists()
    assert "ausgeschaltet" in pro.get(reverse("care:message_thread", args=[s.pk])).content.decode()
    assert person.get(f"/api/v1/sharing/messages/{s.pk}").json()["state"] == "off"
    on = person.put(f"/api/v1/sharing/messages/{s.pk}/switch", {"off": False}, content_type="application/json").json()
    assert on["said"][0]["text"] == "Nachrichten sind wieder möglich."
    assert person.get(f"/api/v1/sharing/messages/{s.pk}").json()["state"] == "open"


def test_nobody_changes_a_message(alice, doc):
    from sharing import messages as M
    from sharing.models import Message, Share

    s = share(alice, doc)
    with subject_context(alice.subject_id):
        m = M.send(Share.objects.get(pk=s.pk), Message.PERSON, "Synthetic original")
        with pytest.raises(DatabaseError), transaction.atomic(using="data"):
            Message.objects.filter(pk=m.pk).update(box={"ct": "forged"})


def test_messages_are_in_the_person_s_export(alice, doc):
    from accounts.data import export_user_data
    from sharing import messages as M
    from sharing.models import Message, Share

    s = share(alice, doc)
    with subject_context(alice.subject_id):
        M.send(Share.objects.get(pk=s.pk), Message.PERSON, "Synthetic exported")
        data = export_user_data(alice)
    assert data["messages"][0]["text"] == "Synthetic exported" and data["messages"][0]["from"] == "me"


def test_reminder_mails_can_be_switched_off(alice, client):
    login(client, "alice@example.com")
    client.post(reverse("notification_settings"), {"message_mail": "now"})  # unticked: off
    alice.refresh_from_db()
    assert alice.reminder_mail is False
    page = client.get(reverse("notification_settings")).content.decode()
    assert "Erinnerungen per E-Mail" in page
