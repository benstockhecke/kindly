"""
Uploads in pieces (ADR-0160): a large file goes in pieces, each stored encrypted on its own; pieces can come in any
order and again; the worker reads them as one file; broken uploads are removed after two days. Synthetic card.
"""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from conftest import db_role, login
from core.rls import subject_context
from sources import files, pieces
from sources.models import Blob, FileUpload, RawRecord
from synthetic_resmed import sd_card, zip_bytes
from test_sources_ui import reauthenticate

pytestmark = pytest.mark.django_db
SIZE = 4096


@pytest.fixture
def small(monkeypatch):
    monkeypatch.setattr(pieces, "PIECE_BYTES", SIZE)


@pytest.fixture
def alice(make_user, client):
    user = make_user("alice@example.com")
    login(client, "alice@example.com")
    reauthenticate(client)
    return user


def _start(client, size, source="resmed"):
    return client.post(reverse("sources:upload_start", args=[source]), {"size": size, "device_tz": "Europe/Berlin"})


def _piece(client, upload_id, number, data, source="resmed"):
    return client.post(
        reverse("sources:upload_piece", args=[source, upload_id, number]), data, content_type="application/octet-stream"
    )


def test_a_card_in_pieces_in_any_order_and_again_is_imported(client, alice, small):
    data = zip_bytes(sd_card(days=2))
    started = _start(client, len(data)).json()
    count = started["pieces"]
    assert count == -(-len(data) // SIZE) and started["received"] == []
    order = list(range(count))[::-1]
    for n in order[:-1]:
        assert _piece(client, started["id"], n, data[n * SIZE : (n + 1) * SIZE]).status_code == 200
    state = client.get(reverse("sources:upload_state", args=["resmed", started["id"]])).json()
    assert state["received"] == sorted(order[:-1])
    finish = reverse("sources:upload_finish", args=["resmed", started["id"]])
    assert client.post(finish).status_code == 409  # one is missing
    _piece(client, started["id"], 0, data[:SIZE])
    _piece(client, started["id"], 0, data[:SIZE])  # sent again: replaces, does not add
    with subject_context(alice.subject_id):
        assert Blob.objects.filter(upload_id=started["id"]).count() == count
    assert client.post(finish).json()["done"]
    with db_role("kindly_worker"):
        assert files.process_uploads() == 1
    with subject_context(alice.subject_id):
        upload = FileUpload.objects.get(pk=started["id"])
        assert upload.status == "done", upload.error
        assert RawRecord.objects.filter(subject_id=alice.subject_id, data_type="daily").count() == 2
        assert not Blob.objects.filter(upload_id=upload.pk).exists()  # the pieces are gone


def test_a_piece_too_long_or_too_short_is_refused(client, alice, small):
    started = _start(client, SIZE + 10).json()
    assert _piece(client, started["id"], 0, b"x" * (SIZE + 1)).status_code == 409
    assert _piece(client, started["id"], 1, b"x" * 9).status_code == 409  # the last one has 10 bytes
    assert _piece(client, started["id"], 2, b"x").status_code == 400  # there is no third
    with subject_context(alice.subject_id):
        assert not Blob.objects.filter(upload_id=started["id"]).exists()


def test_limits_and_someone_elses_upload(client, alice, make_user, small):
    from django.test import Client

    assert _start(client, 5 * 1024**3).status_code == 400  # above the source's 4 GiB
    started = _start(client, 100).json()
    bob = make_user("bob@example.com")
    other = Client()
    login(other, "bob@example.com")
    assert _piece(other, started["id"], 0, b"x" * 100).status_code == 404  # not Bob's
    assert bob.subject_id != alice.subject_id


def test_uploads_begun_and_never_finished_count_against_the_space(client, alice, small, monkeypatch):
    monkeypatch.setattr(pieces, "QUOTA_BYTES", 250)
    assert _start(client, 100).status_code == 200
    assert _start(client, 100).status_code == 200
    assert _start(client, 100).status_code == 400  # nothing arrived yet, but 200 bytes are announced


def test_an_upload_without_a_piece_for_two_days_is_removed(client, alice, small):
    started = _start(client, 100).json()
    _piece(client, started["id"], 0, b"x" * 100)
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        FileUpload.objects.filter(pk=started["id"]).update(
            created_at=timezone.now() - timedelta(days=5), last_piece_at=timezone.now() - timedelta(days=1)
        )
    with db_role("kindly_worker"):  # across people, as the worker
        assert started["id"] not in [pk for pk, _s in files.stale_uploads()]
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        FileUpload.objects.filter(pk=started["id"]).update(last_piece_at=timezone.now() - timedelta(days=3))
    with db_role("kindly_worker"):
        assert started["id"] in [pk for pk, _s in files.stale_uploads()]
    with db_role("kindly_worker"):
        files.process_uploads()
    with subject_context(alice.subject_id):
        assert FileUpload.objects.get(pk=started["id"]).status == "failed"
        assert not Blob.objects.filter(upload_id=started["id"]).exists()


def test_the_page_offers_the_folder_and_leaving_out_the_recordings(client, alice):
    page = client.get(reverse("sources:upload", args=["resmed"])).content.decode()
    assert (
        "data-pieces=" in page
        and "webkitdirectory" in page
        and "_BRP" in page
        and "PLD" not in page.split("data-skip=", 1)[1][:60]
    )
    assert "webkitdirectory" not in client.get(reverse("sources:upload", args=["apple_health"])).content.decode()


def test_the_page_learns_which_files_are_there_already(client, alice, small, make_user):
    """request, 2026-12-13: "Ich will, dass der Uploader nur das hochlädt, was nicht schon vorhanden ist, bzw. was korrupt
    übertragen wurde": path, size and SHA-256 of what kindly holds; the page compares and sends only the rest."""
    import hashlib

    known = reverse("sources:upload_known", args=["resmed"])
    assert client.get(known).json() == {"files": {}}
    card = sd_card(days=2)
    data = zip_bytes(card)
    started = _start(client, len(data)).json()
    for n in range(started["pieces"]):
        _piece(client, started["id"], n, data[n * SIZE : (n + 1) * SIZE])
    client.post(reverse("sources:upload_finish", args=["resmed", started["id"]]))
    with db_role("kindly_worker"):
        files.process_uploads()
    found = client.get(known).json()["files"]
    assert found  # the files of the card, each with its size and digest
    path, (size, digest) = next(iter(found.items()))
    assert path in card and size == len(card[path]) and digest == hashlib.sha256(card[path]).hexdigest()
    from django.test import Client

    other = Client()
    make_user("bob@example.com")
    login(other, "bob@example.com")
    assert other.get(known).json() == {"files": {}}  # only one's own
    assert client.get(reverse("sources:upload_known", args=["garmin"])).status_code == 404
