"""
File input (ADR-0011): encrypted blobs, archive limits, EDF reader.
All data is synthetic.
"""

import io
import zipfile
from datetime import datetime

import pytest
from django.db import ProgrammingError, connections, transaction

from conftest import db_role
from core.rls import ensure_subject, subject_context
from sources import edf, files
from sources.adapters import InvalidResponse
from sources.files import CHUNK_SIZE, Archive, BlobReader, BlobWriter, read_blob, store_blob
from sources.models import Blob, BlobChunk
from synthetic_resmed import STR_SIGNALS, annotations_file, crc, str_file, write_edf, zip_bytes

pytestmark = pytest.mark.django_db


@pytest.fixture
def subject(make_user):
    user = make_user("alice@example.com")
    ensure_subject(user.subject_id)
    return user.subject_id


# --- Blobs ------------------------------------------------------------------------------


@pytest.mark.parametrize("size", [0, 1, CHUNK_SIZE - 1, CHUNK_SIZE, CHUNK_SIZE + 1, 2 * CHUNK_SIZE + CHUNK_SIZE // 2])
def test_blob_round_trip(subject, size):
    data = bytes(range(256)) * (size // 256) + bytes(size % 256)
    with subject_context(subject):
        blob = store_blob(subject, data)  # written by the web role
        assert blob.size == size and blob.complete
        assert blob.chunks == max(1, -(-size // CHUNK_SIZE))
    with db_role("kindly_worker"), subject_context(subject):
        assert read_blob(Blob.objects.get(pk=blob.pk)) == data


def test_blob_is_seekable(subject):
    data = b"".join(n.to_bytes(4, "big") for n in range(CHUNK_SIZE // 2))  # 2 chunks
    with subject_context(subject):
        blob = store_blob(subject, data)
    with db_role("kindly_worker"), subject_context(subject):
        reader = BlobReader(Blob.objects.get(pk=blob.pk))
        reader.seek(CHUNK_SIZE - 2)
        assert reader.read(4) == data[CHUNK_SIZE - 2 : CHUNK_SIZE + 2]
        reader.seek(-3, io.SEEK_END)
        assert reader.read() == data[-3:]


def test_chunks_are_not_stored_in_plain_text(subject):
    data = b"synthetic plain text " * 1000
    with subject_context(subject):
        blob = store_blob(subject, data)
    with db_role("kindly_worker"), subject_context(subject):
        stored = b"".join(
            bytes(c) for c in BlobChunk.objects.filter(blob_id=blob.pk).values_list("ciphertext", flat=True)
        )
    assert b"synthetic" not in stored


def test_web_role_cannot_read_chunks_or_keys(subject):
    with subject_context(subject):
        blob = store_blob(subject, b"synthetic")
    for query in ["SELECT ciphertext FROM blob_chunk", "SELECT wrapped_key FROM blob"]:
        with pytest.raises(ProgrammingError, match="permission denied"):
            with transaction.atomic(using="data"), connections["data"].cursor() as cursor:
                cursor.execute(query)
    with pytest.raises(Exception):
        read_blob(blob)  # and no private key in the web process anyway


def test_swapped_or_cut_chunks_are_detected(subject):
    data = bytes(3 * CHUNK_SIZE)
    with subject_context(subject):
        blob = store_blob(subject, data)
    with db_role("kindly_owner"), subject_context(subject):
        # Cut off: pretend the second-to-last chunk is the last one.
        BlobChunk.objects.filter(blob_id=blob.pk, seq=2).delete()
        Blob.objects.filter(pk=blob.pk).update(chunks=2)
    with db_role("kindly_worker"), subject_context(subject):
        with pytest.raises(InvalidResponse):
            read_blob(Blob.objects.get(pk=blob.pk))


def test_incomplete_blob_is_rejected(subject):
    with subject_context(subject):
        writer = BlobWriter(subject)
        writer.write(b"synthetic")  # never closed
    with db_role("kindly_worker"), subject_context(subject):
        with pytest.raises(InvalidResponse):
            BlobReader(Blob.objects.get(pk=writer.blob.pk))


def test_other_subject_cannot_see_blobs(subject, make_user):
    bob = make_user("bob@example.com")
    ensure_subject(bob.subject_id)
    with subject_context(subject):
        store_blob(subject, b"synthetic")
    with subject_context(bob.subject_id):
        assert not Blob.objects.exists()


# --- Archives -------------------------------------------------------------------------


def archive_of(members: dict) -> Archive:
    return Archive(io.BytesIO(zip_bytes(members)))


def test_archive_normalises_paths():
    archive = archive_of({"card/STR.edf": b"x", "card/./DATALOG/a.edf": b"y"})
    assert archive.paths == ["card/DATALOG/a.edf", "card/STR.edf"]
    assert archive.read("card/STR.edf") == b"x"
    assert archive.read("card/DATALOG/a.edf", limit=0) == b""


@pytest.mark.parametrize("name", ["../evil.edf", "/etc/passwd", "a/../../evil"])
def test_archive_rejects_paths_leaving_it(name):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr(zipfile.ZipInfo(name), b"x")
    with pytest.raises(InvalidResponse):
        Archive(io.BytesIO(buffer.getvalue()))


def test_archive_rejects_non_zip():
    with pytest.raises(InvalidResponse):
        Archive(io.BytesIO(b"not a zip file at all"))


def test_archive_limits(monkeypatch):
    monkeypatch.setattr(files, "MAX_MEMBERS", 2)
    with pytest.raises(InvalidResponse, match="too many"):
        archive_of({"a": b"1", "b": b"2", "c": b"3"})
    monkeypatch.setattr(files, "MAX_MEMBERS", 50_000)
    monkeypatch.setattr(files, "MAX_MEMBER_BYTES", 10)
    with pytest.raises(InvalidResponse, match="too large"):
        archive_of({"a": b"x" * 11}).read("a")


def test_archive_rejects_zip_bombs():
    archive = archive_of({"bomb": bytes(5 * CHUNK_SIZE)})  # zeros compress extremely well
    with pytest.raises(InvalidResponse, match="compressed"):
        archive.read("bomb")


# --- EDF ------------------------------------------------------------------------------


def test_edf_header_and_physical_values():
    raw = str_file(datetime(2026, 11, 1, 12), days=2, unused_day=1)
    f = edf.EdfFile(raw)
    h = f.header
    assert h.start == datetime(2026, 11, 1, 12, 0, 0) and h.records == 2 and h.record_duration == 86400
    assert [s.label for s in h.signals] == [s["label"] for s in STR_SIGNALS] + ["Crc16"]
    leak = f.signal("Leak.50")
    assert f.physical(0, leak) == [0.24]  # 12 of 0..100 digital -> 0..2 L/s
    assert f.physical(1, leak) == [None]  # -1 is outside the digital range: no value
    assert f.physical(0, f.signal("S.EPR.Level")) == [2.0]  # digital 50..150 -> 1..3


def test_edf_annotations():
    raw = annotations_file(datetime(2026, 11, 1, 22, 30), [(600, 10, "Obstructive Apnea"), (3600, None, "Arousal")])
    f = edf.EdfFile(raw)
    assert f.header.reserved == "EDF+D" and f.header.record_duration == 0
    assert f.annotations() == [
        (0.0, None, "Recording starts"),
        (600.0, 10.0, "Obstructive Apnea"),
        (3600.0, None, "Arousal"),
    ]


def test_edf_unknown_record_count_is_derived():
    sig = {"label": "X", "phys": (0, 1), "dig": (0, 1), "samples": 2}
    raw = write_edf(datetime(2026, 1, 1), [sig], [[[0, 1]], [[1, 0]]], record_duration=1, records_field=-1)
    assert edf.EdfFile(raw).header.records == 2


@pytest.mark.parametrize(
    "damage",
    [
        lambda raw: raw[:100],  # header cut off
        lambda raw: raw[:-10],  # data shorter than the header says
        lambda raw: raw[:8] + "é".encode() + raw[10:],  # not ASCII
        lambda raw: raw[:168] + b"31.02.26" + raw[176:],  # impossible date
    ],
)
def test_damaged_edf_is_rejected(damage):
    raw = str_file(datetime(2026, 11, 1, 12), days=1)
    with pytest.raises(edf.EdfError):
        edf.EdfFile(damage(raw))


def test_two_digit_years():
    sig = [crc()]
    old = write_edf(datetime(1999, 1, 1), sig, [[[0]]], record_duration=1)
    assert edf.EdfFile(old).header.start.year == 1999
