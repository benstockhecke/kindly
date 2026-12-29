"""
Source pages: connect, status, disconnect (acceptance criteria 3 and 6).
Uses the synthetic demo source; all keys are synthetic.
"""

import pytest
from django.urls import reverse

from conftest import PASSWORD, db_role, login, source_page, source_question, sources_page
from core.rls import subject_context
from sources.models import RawRecord, SourceConnection, SourceCredential, SyncState
from test_sync import work

pytestmark = pytest.mark.django_db

KEY = "demo-synthetic-key-123"


@pytest.fixture
def alice(make_user):
    return make_user("alice@example.com")


def reauthenticate(client, password=PASSWORD):
    return client.post(reverse("account_reauthenticate"), {"password": password})


@pytest.fixture
def signed_in(client, alice):
    """Signed in and freshly re-authenticated (valid for 5 minutes)."""
    login(client, "alice@example.com")
    reauthenticate(client)
    return client


def connect_demo(client, key=KEY, depth="90"):
    return client.post(
        reverse("sources:connect", args=["demo"]), {"credential_api_key": key, "initial_depth_days": depth}
    )


def test_pages_require_login(client):
    for name in ["sources:index"]:
        response = client.get(reverse(name))
        assert response.status_code == 302 and response.url.startswith(reverse("account_login"))
    response = client.get(reverse("sources:connect", args=["demo"]))
    assert response.status_code == 302 and response.url.startswith(reverse("account_login"))


def test_connect_requires_fresh_login(client, alice):
    # Even right after signing in: sensitive pages ask for the password again.
    login(client, "alice@example.com")
    for name in ["sources:connect", "sources:disconnect", "sources:delete_data"]:
        response = client.get(reverse(name, args=["demo"]))
        assert response.status_code == 302, name
        assert response.url.startswith(reverse("account_reauthenticate")), name

    reauthenticate(client, password="wrong password entirely")
    assert client.get(reverse("sources:connect", args=["demo"])).status_code == 302

    reauthenticate(client)
    assert client.get(reverse("sources:connect", args=["demo"])).status_code == 200


def test_connect_stores_encrypted_key_and_worker_verifies(signed_in, alice):
    assert signed_in.get(reverse("sources:connect", args=["demo"])).status_code == 200
    response = connect_demo(signed_in)
    assert response.status_code == 302
    with subject_context(alice.subject_id):
        conn = SourceConnection.objects.get()
        assert (conn.status, conn.initial_depth_days) == ("pending", 90)
        assert SourceCredential.objects.filter(connection=conn).exists()

    work()
    overview = sources_page(signed_in)
    assert "module--ok" in overview and reverse("sources:detail", args=["demo"]) in overview
    page = source_page(signed_in, "demo")
    assert "Schritte" in page or "Steps" in page
    with subject_context(alice.subject_id):
        assert SourceConnection.objects.get().status == "active"
        assert RawRecord.objects.filter(source="demo").exists()


def test_key_is_never_shown_again(signed_in):
    connect_demo(signed_in)
    work()
    assert KEY not in sources_page(signed_in) and KEY not in source_page(signed_in, "demo")
    asked = source_question(signed_in, "demo", "connect")
    assert 'name="credential_api_key" type="password"' in asked["text"] and KEY not in str(asked)
    # Not even when the form is shown again after an error.
    response = connect_demo(signed_in, depth="not-a-number")
    assert response.status_code == 302 and response.url == reverse("sources:connect", args=["demo"])
    again = signed_in.post(
        "/api/v1/sources/demo/ask/connect",
        {"values": {"credential_api_key": KEY, "initial_depth_days": "not-a-number"}},
        content_type="application/json",
    ).json()
    wrong = [f["name"] for f in again["page"]["form"]["fields"] if f["errors"]]
    assert again["next"] == "" and wrong == ["initial_depth_days"] and KEY not in str(again)


def test_key_is_not_stored_in_plain_text(signed_in, alice):
    connect_demo(signed_in)
    from conftest import db_role

    with subject_context(alice.subject_id), db_role("kindly_worker"):
        assert KEY.encode() not in bytes(SourceCredential.objects.get().ciphertext)


def test_new_key_for_existing_connection_is_checked_again(signed_in, alice):
    connect_demo(signed_in)
    work()
    connect_demo(signed_in, key="demo-another-synthetic-key")
    with subject_context(alice.subject_id):
        assert SourceConnection.objects.get().status == "pending"
        assert SourceCredential.objects.count() == 1
    work()
    with subject_context(alice.subject_id):
        conn = SourceConnection.objects.get()
    # The demo derives the account from the key: a different key is a
    # different account, which must stop the connection.
    assert conn.status == "needs_attention"


def test_disconnect_requires_an_explicit_choice(signed_in, alice):
    connect_demo(signed_in)
    work()
    response = signed_in.post(reverse("sources:disconnect", args=["demo"]), {})
    assert response.url == reverse("sources:disconnect", args=["demo"])  # back to the question, nothing happened
    asked = source_question(signed_in, "demo", "disconnect")
    choice = asked["page"]["form"]["fields"][0]
    assert choice["kind"] == "radio" and choice["value"] == "" and len(choice["choices"]) == 2  # no default
    told = signed_in.post("/api/v1/sources/demo/ask/disconnect", {"values": {}}, content_type="application/json").json()
    assert told["next"] == "" and told["page"]["form"]["fields"][0]["errors"]
    with subject_context(alice.subject_id):
        assert SourceConnection.objects.exists()


@pytest.mark.parametrize("choice, data_left", [("keep", True), ("delete", False)])
def test_disconnect_keeps_or_deletes_data(signed_in, alice, choice, data_left):
    connect_demo(signed_in)
    work()
    response = signed_in.post(reverse("sources:disconnect", args=["demo"]), {"data": choice})
    assert response.status_code == 302
    with subject_context(alice.subject_id):
        assert not SourceConnection.objects.exists()
        assert not SourceCredential.objects.exists()
        assert not SyncState.objects.exists()
        assert RawRecord.objects.exists() is data_left


def test_kept_data_can_be_deleted_later(signed_in, alice):
    connect_demo(signed_in)
    work()
    signed_in.post(reverse("sources:disconnect", args=["demo"]), {"data": "keep"})
    assert "früheren Verbindung" in sources_page(signed_in)
    assert reverse("sources:delete_data", args=["demo"]) in source_page(signed_in, "demo")
    signed_in.post(reverse("sources:delete_data", args=["demo"]), {"confirm": "on"})
    with subject_context(alice.subject_id):
        assert not RawRecord.objects.exists()


def test_sync_now_and_check_again(signed_in, alice):
    connect_demo(signed_in)
    work()
    signed_in.post(reverse("sources:sync_now", args=["demo"]))
    with subject_context(alice.subject_id):
        assert all(s.next_run_at is not None for s in SyncState.objects.all())
        SourceConnection.objects.update(status="needs_attention")
    signed_in.post(reverse("sources:sync_now", args=["demo"]))
    with subject_context(alice.subject_id):
        assert SourceConnection.objects.get().status == "pending"


def test_users_do_not_see_each_others_sources(client, signed_in, alice, make_user):
    connect_demo(signed_in)
    work()
    make_user("bob@example.com")
    other = client.__class__()
    login(other, "bob@example.com")
    assert other.get("/api/v1/sources").json()["connected"] == []  # the app then says: none connected yet
    assert other.get("/api/v1/sources/demo").json()["connected"] is False
    page = source_page(other, "demo")
    assert reverse("sources:disconnect", args=["demo"]) not in page
    assert reverse("sources:connect", args=["demo"]) in page


def test_unknown_source_is_404(signed_in):
    assert signed_in.get(reverse("sources:connect", args=["nope"])).status_code == 404


def test_failed_run_is_marked_solved_after_a_later_success(signed_in, alice):
    """An old error in the run history must not look current (request, 2026-12-03."""
    from datetime import timedelta

    from django.utils import timezone

    from sources.models import ImportRun

    connect_demo(signed_in)
    with subject_context(alice.subject_id):
        conn = SourceConnection.objects.get()
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        for data_type in ("steps", "never_again"):
            ImportRun.objects.create(
                subject_id=alice.subject_id,
                connection=conn,
                source="demo",
                kind="sync",
                data_type=data_type,
                adapter_version="1",
                status="failed",
                error="the source no longer knows this key",
                started_at=timezone.now() - timedelta(hours=1),
            )
    work()
    page = source_page(signed_in, "demo")
    assert page.count("run-solved__note") == 1  # only the data type that worked again


def test_the_api_of_the_sources_needs_a_fresh_sign_in_for_what_changes_a_connection(client, alice):
    """ADR-0162 (addendum 2026-12-12): connecting, disconnecting and deleting are refused with 401 when the
    password was not confirmed lately, as the pages ask for it; looking, fetching now and the data types are not."""
    login(client, "alice@example.com")  # signed in, the password not confirmed again
    for what in ("connect", "disconnect", "delete-data", "delete-type", "device-add", "device-remove"):
        assert client.get(f"/api/v1/sources/demo/ask/{what}").status_code == 401, what
        sent = client.post(
            f"/api/v1/sources/demo/ask/{what}",
            {"values": {"credential_api_key": KEY, "initial_depth_days": "90"}},
            content_type="application/json",
        )
        assert sent.status_code == 401, what
    with subject_context(alice.subject_id):
        assert not SourceConnection.objects.exists()  # nothing was stored
    assert client.get("/api/v1/sources").status_code == 200 and client.get("/api/v1/sources/demo").status_code == 200
    reauthenticate(client)
    assert client.get("/api/v1/sources/demo/ask/nonsense").status_code == 404
    done = client.post(
        "/api/v1/sources/demo/ask/connect",
        {"values": {"credential_api_key": KEY, "initial_depth_days": "90"}},
        content_type="application/json",
    ).json()
    assert done["next"] == reverse("sources:detail", args=["demo"]) and done["page"] is None
    assert done["said"][0]["level"] == "success" and KEY not in str(done)
    work()
    shown = client.get("/api/v1/sources/demo").json()
    assert shown["connected"] and shown["status"] == "ok" and [a["kind"] for a in shown["actions"]][0] == "sync"
    assert client.post("/api/v1/sources/demo/sync").json()["said"][0]["level"] == "info"
    names = [c["name"] for c in shown["choices"]]
    saved = client.put("/api/v1/sources/demo/data-types", {"on": names[:1]}, content_type="application/json").json()
    assert saved["saved"] and [c["on"] for c in client.get("/api/v1/sources/demo").json()["choices"]].count(True) >= 1
    assert client.put("/api/v1/sources/nope/data-types", {"on": []}, content_type="application/json").status_code == 404
