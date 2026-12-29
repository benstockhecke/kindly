"""
ResMed source and the upload path end to end (ADR-0011), with a synthetic SD
card (tests/synthetic_resmed.py). All data is synthetic.
"""

import io
import json
import logging
from datetime import UTC, datetime

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from conftest import db_role, login, source_page, source_question
from core.rls import subject_context
from sources import files, registry
from sources.adapters import InvalidResponse
from sources.files import Archive
from sources.models import Blob, BlobChunk, FileUpload, ImportRun, RawFile, RawRecord, SourceConnection, SourceDevice
from sources.resmed.source import ResMedSource
from synthetic_resmed import SERIAL, SETTINGS, sd_card, str_file, zip_bytes
from test_sources_ui import reauthenticate

TZ = "Europe/Berlin"


def imported(files_: dict, tz=TZ):
    return ResMedSource().import_archive(Archive(io.BytesIO(zip_bytes(files_))), tz)


# --- Reading the card -------------------------------------------------------------------


def test_card_is_read_into_records_and_files():
    result = imported(sd_card(days=3))
    assert result.account_id == SERIAL
    assert {k: len(v) for k, v in result.records.items()} == {
        "device": 1,
        "settings": 1,
        "daily": 3,
        "sessions": 3,
        "recordings": 6,
        "night": 3,
    }
    # Every file of the format is kept; Finder junk is not (and not counted as foreign).
    assert "STR.edf" in result.files and "SETTINGS/CurrentSettings.json" in result.files
    assert sum(1 for p in result.files if p.startswith("DATALOG/")) == 3 * 8
    assert ".DS_Store" not in result.files and result.ignored == 0


def test_daily_records():
    day = imported(sd_card(days=2)).records["daily"][0]
    assert day.key == "2026-11-01"
    values = day.payload["values"]
    assert values["Duration"] == 480 and values["AHI"] == 1.5 and values["Leak.50"] == 0.24
    assert values["MaskOn"][:2] == [600, None]  # unused slots are null
    assert day.payload["units"]["Leak.50"] == "L/s"
    # The therapy day starts at noon, device time, here Berlin (UTC+1 in November).
    assert day.occurred_at == datetime(2026, 11, 1, 11, 0, tzinfo=UTC) and day.occurred_tz == TZ


def test_days_without_any_value_are_skipped():
    card = sd_card(days=1)
    card["STR.edf"] = str_file(datetime(2026, 11, 1, 12), 3, unused_day=1)
    assert [r.key for r in imported(card).records["daily"]] == ["2026-11-01", "2026-11-03"]


def test_sessions_and_recordings():
    result = imported(sd_card(days=1))
    [session] = result.records["sessions"]
    assert session.key == "20261101_223000"
    assert session.payload["therapy_day"] == "2026-11-01"
    assert [e["type"] for e in session.payload["events"]] == ["Obstructive Apnea", "Hypopnea", "Arousal"]
    assert session.payload["events"][0] == {"onset_s": 600.0, "duration_s": 10.0, "type": "Obstructive Apnea"}
    assert session.payload["csr"] == []
    first, second = result.records["recordings"]
    assert first.payload["duration_s"] == 180.0 and set(first.payload["files"]) == {"BRP", "PLD", "SA2"}
    assert first.payload["files"]["BRP"]["signals"][0] == {"label": "Flow.40ms", "unit": "L/s", "rate_hz": 25.0}
    # After midnight, still the same therapy day (folder), other date in the name.
    assert second.key == "20261102_003000" and second.payload["therapy_day"] == "2026-11-01"
    assert second.occurred_at == datetime(2026, 11, 1, 23, 30, tzinfo=UTC)


def test_settings_record_keyed_by_time_applied():
    [settings] = imported(sd_card()).records["settings"]
    assert settings.key == "2026-07-27T20:08:00.000Z"
    assert settings.occurred_at == datetime(2026, 7, 27, 20, 8, tzinfo=UTC)
    assert settings.payload == SETTINGS


def test_card_inside_a_folder_and_foreign_files():
    result = imported(sd_card(prefix="SD Card Copy/", extra={"notes.txt": b"x"}) | {"other/readme.txt": b"y"})
    assert result.account_id == SERIAL and "STR.edf" in result.files
    assert result.ignored == 2


def test_airsense_10_identification():
    card = sd_card(serial="99999999999")
    del card["Identification.json"]
    card["Identification.tgt"] = b"#IMF 0001\n#SRN 99999999999\n#PNA AirSense_10_AutoSet\n"
    result = imported(card)
    assert result.account_id == "99999999999"
    assert result.records["device"][0].payload["PNA"] == "AirSense_10_AutoSet"


def day_folders(card: dict, *days: str, with_datalog=False) -> dict:
    """What zipping selected day folders in the Finder gives: no DATALOG/ around them."""
    picked = {p: d for p, d in card.items() if any(p.startswith(f"DATALOG/{day}/") for day in days)}
    return picked if with_datalog else {p.removeprefix("DATALOG/"): d for p, d in picked.items()}


@pytest.mark.parametrize("with_datalog", [False, True])
def test_day_folders_alone(with_datalog):
    card = sd_card(days=3)
    result = imported(day_folders(card, "20261102", "20261103", with_datalog=with_datalog))
    assert result.account_id == SERIAL  # from the EDF headers
    assert sorted(result.records) == ["night", "recordings", "sessions"]  # the course of the night: ADR-0161
    assert len(result.records["sessions"]) == 2 and len(result.records["recordings"]) == 4
    assert all(p.startswith("DATALOG/2026110") for p in result.files)  # same paths as from the whole card
    assert set(result.files) <= set(card)


def test_settings_alone_name_no_device():
    result = imported({"CurrentSettings.json": sd_card()["SETTINGS/CurrentSettings.json"]})
    assert result.account_id == "" and list(result.files) == ["SETTINGS/CurrentSettings.json"]
    assert len(result.records["settings"]) == 1


def test_files_of_two_devices_are_refused():
    mixed = day_folders(sd_card(), "20261101") | day_folders(sd_card(serial="00000000002", days=2), "20261102")
    with pytest.raises(InvalidResponse, match="more than one device"):
        imported(mixed)
    card = sd_card()
    card["STR.edf"] = str_file(datetime(2026, 11, 1, 12), 3, serial="00000000002")
    with pytest.raises(InvalidResponse, match="more than one device"):
        imported(card)  # Identification.json and STR.edf disagree


def test_same_file_twice_is_refused():
    card = sd_card(days=1)
    with pytest.raises(InvalidResponse, match="more than once"):
        imported({"a/STR.edf": card["STR.edf"], "b/STR.edf": card["STR.edf"]})


def test_single_files_are_recognised():
    card, source = sd_card(), ResMedSource()
    assert source.single_file(card["SETTINGS/CurrentSettings.json"]) == "SETTINGS/CurrentSettings.json"
    assert source.single_file(card["Identification.json"]) == "Identification.json"
    assert source.single_file(card["STR.edf"]) == "STR.edf"
    eve = next(d for p, d in card.items() if p.endswith("_EVE.edf"))
    assert source.single_file(eve) is None  # a session file alone makes no sense
    assert source.single_file(b"random bytes") is None


@pytest.mark.parametrize(
    "card",
    [
        {"random/file.txt": b"x"},
        {"Identification.json": b"not json", "STR.edf": b""},
        {"Identification.json": json.dumps({"FlowGenerator": {}}).encode()},
    ],
)
def test_not_a_resmed_card(card):
    with pytest.raises(InvalidResponse):
        imported(card)


def test_damaged_str_file_rejects_the_import():
    card = sd_card()
    card["STR.edf"] = card["STR.edf"][:300]
    with pytest.raises(InvalidResponse):
        imported(card)


# --- Upload and import -----------------------------------------------------------------


@pytest.fixture
def alice(make_user):
    return make_user("alice@example.com")


@pytest.fixture
def signed_in(client, alice):
    login(client, "alice@example.com")
    reauthenticate(client)
    return client


@pytest.fixture
def temp_dir(settings, tmp_path):
    settings.FILE_UPLOAD_TEMP_DIR = str(tmp_path)
    settings.FILE_UPLOAD_MAX_MEMORY_SIZE = 0  # Django's default handler would write everything to disk
    return tmp_path


def upload(client, data: bytes, tz=TZ):
    return client.post(
        reverse("sources:upload", args=["resmed"]),
        {
            "device_tz": tz,
            "archive": SimpleUploadedFile("card.zip", data, "application/zip"),
        },
    )


def process():
    with db_role("kindly_worker"):
        return files.process_uploads()


def rows(user, model, **filters):
    with subject_context(user.subject_id):
        return list(model.objects.filter(**filters))


@pytest.mark.django_db
def test_upload_and_import(signed_in, alice, temp_dir, caplog):
    data = zip_bytes(sd_card(days=3))
    response = upload(signed_in, data)
    assert response.status_code == 302 and response.url == reverse("sources:detail", args=["resmed"])
    assert list(temp_dir.iterdir()) == []  # nothing in plain text on disk
    [up] = rows(alice, FileUpload)
    assert up.status == "uploaded" and up.size == len(data) and up.device_tz == TZ
    with caplog.at_level(logging.DEBUG):
        assert process() == 1

    [up] = rows(alice, FileUpload)
    assert up.status == "done", up.error
    assert up.files_new == 2 + 2 + 1 + 3 * 8 and up.files_unchanged == 0
    assert up.blob_id is None  # the archive itself is gone
    [conn] = rows(alice, SourceConnection)
    assert conn.status == "active" and [d.external_id for d in rows(alice, SourceDevice)] == [SERIAL]
    records = rows(alice, RawRecord)
    assert {r.data_type for r in records} == {"device", "settings", "daily", "sessions", "recordings", "night"}
    assert len(rows(alice, RawFile)) == up.files_new
    [run] = rows(alice, ImportRun)
    assert run.kind == "upload" and run.status == "success" and run.created == len(records)
    assert "Obstructive" not in caplog.text and SERIAL not in caplog.text


@pytest.mark.django_db
def test_original_files_are_kept_unchanged(signed_in, alice, temp_dir):
    card = sd_card(days=1)
    upload(signed_in, zip_bytes(card))
    process()
    with db_role("kindly_worker"), subject_context(alice.subject_id):
        stored = RawFile.objects.get(path="STR.edf")
        assert files.read_blob(Blob.objects.get(pk=stored.blob_id)) == card["STR.edf"]


@pytest.mark.django_db
def test_same_card_again_adds_nothing(signed_in, alice, temp_dir):
    data = zip_bytes(sd_card(days=2))
    upload(signed_in, data)
    process()
    before = len(rows(alice, RawRecord)), len(rows(alice, RawFile))
    upload(signed_in, data)
    process()
    latest = rows(alice, FileUpload)[-1]
    assert latest.status == "done" and latest.files_new == 0 and latest.files_unchanged == before[1]
    assert (len(rows(alice, RawRecord)), len(rows(alice, RawFile))) == before


@pytest.mark.django_db
def test_newer_card_adds_new_nights_and_replaces_changed_files(signed_in, alice, temp_dir):
    upload(signed_in, zip_bytes(sd_card(days=2)))
    process()
    upload(signed_in, zip_bytes(sd_card(days=3)))  # one more night; STR.edf grew
    process()
    latest = sorted(rows(alice, FileUpload), key=lambda u: u.pk)[-1]
    assert latest.files_new == 8 and latest.files_changed == 1  # STR.edf
    assert len(rows(alice, RawRecord, data_type="daily")) == 3
    assert len(rows(alice, RawFile, path="STR.edf")) == 1


@pytest.mark.django_db
def test_changed_settings_build_a_history(signed_in, alice, temp_dir):
    upload(signed_in, zip_bytes(sd_card()))
    process()
    changed = json.loads(json.dumps(SETTINGS))
    changed["FlowGenerator"]["SettingProfiles"]["Attributes"]["AppliedDateTime"] = "2026-11-20T19:00:00.000Z"
    upload(signed_in, zip_bytes(sd_card(settings=changed)))
    process()
    assert sorted(r.source_key for r in rows(alice, RawRecord, data_type="settings")) == [
        "2026-07-27T20:08:00.000Z",
        "2026-11-20T19:00:00.000Z",
    ]


@pytest.mark.django_db
def test_card_of_another_device_is_refused(signed_in, alice, temp_dir):
    upload(signed_in, zip_bytes(sd_card()))
    process()
    upload(signed_in, zip_bytes(sd_card(serial="00000000002")))
    process()
    latest = sorted(rows(alice, FileUpload), key=lambda u: u.pk)[-1]
    assert latest.status == "failed" and "not registered" in latest.error
    assert {r.external_account_id for r in rows(alice, RawRecord)} == {SERIAL}


@pytest.mark.django_db
def test_failed_import_keeps_nothing_of_the_archive(signed_in, alice, temp_dir):
    upload(signed_in, b"this is not a zip file")
    process()
    [up] = rows(alice, FileUpload)
    assert up.status == "failed" and up.error == "the file is neither a ZIP archive nor a known file of this source"
    with db_role("kindly_worker"), subject_context(alice.subject_id):
        assert not Blob.objects.exists() and not BlobChunk.objects.exists()


@pytest.mark.django_db
def test_upload_requires_login_and_fresh_login_without_writing_to_disk(client, alice, temp_dir):
    data = zip_bytes(sd_card())
    response = upload(client, data)
    assert response.status_code == 302 and response.url.startswith(reverse("account_login"))
    login(client, "alice@example.com")
    response = upload(client, data)  # signed in, but no fresh login
    assert response.status_code == 302 and response.url.startswith(reverse("account_reauthenticate"))
    assert list(temp_dir.iterdir()) == []
    assert rows(alice, FileUpload) == []


@pytest.mark.django_db
@pytest.mark.parametrize("size", [3 * files.CHUNK_SIZE + files.CHUNK_SIZE // 2, 10 * files.CHUNK_SIZE])
def test_too_large_upload_is_refused_and_removed(signed_in, alice, temp_dir, monkeypatch, size):
    from sources import registry

    # Just above the limit: stopped while streaming; far above: refused before reading.
    monkeypatch.setattr(registry.get("resmed"), "max_upload_bytes", 3 * files.CHUNK_SIZE)
    upload(signed_in, bytes(size))
    assert list(temp_dir.iterdir()) == []
    assert rows(alice, FileUpload) == []
    with subject_context(alice.subject_id):
        assert not Blob.objects.exists()


@pytest.mark.django_db
def test_upload_needs_valid_time_zone_and_a_file(signed_in, alice, temp_dir):
    response = upload(signed_in, zip_bytes(sd_card()), tz="Mars/Olympus_Mons")
    assert response.status_code == 200
    assert rows(alice, FileUpload) == []
    response = signed_in.post(reverse("sources:upload", args=["resmed"]), {"device_tz": TZ})
    assert response.status_code == 200 and rows(alice, FileUpload) == []


@pytest.mark.django_db
def test_upload_page_and_status(signed_in, alice, temp_dir):
    assert signed_in.get(reverse("sources:upload", args=["resmed"])).status_code == 200
    assert signed_in.get(reverse("sources:connect", args=["resmed"])).url == reverse("sources:upload", args=["resmed"])
    upload(signed_in, zip_bytes(sd_card(days=2)))
    process()
    page = source_page(signed_in, "resmed")
    assert reverse("sources:upload", args=["resmed"]) in page
    assert "Synthetic" not in page


@pytest.mark.django_db
def test_delete_data_removes_records_and_files(signed_in, alice, temp_dir):
    upload(signed_in, zip_bytes(sd_card()))
    process()
    response = signed_in.post(reverse("sources:disconnect", args=["resmed"]), {"data": "delete"})
    assert response.status_code == 302
    assert rows(alice, RawRecord) == [] and rows(alice, RawFile) == []
    with db_role("kindly_worker"), subject_context(alice.subject_id):
        assert not Blob.objects.exists() and not BlobChunk.objects.exists()


@pytest.mark.django_db
def test_account_deletion_removes_files(signed_in, alice, temp_dir):
    from accounts.data import delete_account

    upload(signed_in, zip_bytes(sd_card()))
    process()
    delete_account(alice)
    with db_role("kindly_owner"), subject_context(alice.subject_id):
        assert not Blob.objects.exists() and not BlobChunk.objects.exists() and not RawFile.objects.exists()


@pytest.mark.django_db
def test_other_user_sees_nothing(signed_in, alice, temp_dir, make_user):
    upload(signed_in, zip_bytes(sd_card()))
    process()
    bob = make_user("bob@example.com")
    assert rows(bob, RawFile) == [] and rows(bob, FileUpload) == []


@pytest.mark.django_db
def test_export_lists_files(signed_in, alice, temp_dir):
    from accounts.data import export_user_data

    upload(signed_in, zip_bytes(sd_card(days=1)))
    process()
    with subject_context(alice.subject_id):
        export = export_user_data(alice)
    assert any(f["path"] == "STR.edf" for f in export["raw_files"])
    assert export["uploads"][0]["status"] == "done"


@pytest.mark.django_db
def test_split_uploads_new_nights_then_settings(signed_in, alice, temp_dir):
    card = sd_card(days=3)
    upload(signed_in, zip_bytes(card))
    process()
    newer = sd_card(days=4)
    upload(signed_in, zip_bytes(day_folders(newer, "20261103", "20261104")))  # Finder: two day folders
    process()
    latest = sorted(rows(alice, FileUpload), key=lambda u: u.pk)[-1]
    assert latest.status == "done", latest.error
    assert latest.files_unchanged == 8 and latest.files_new == 8
    assert len(rows(alice, RawRecord, data_type="sessions")) == 4

    changed = json.loads(json.dumps(SETTINGS))
    changed["FlowGenerator"]["SettingProfiles"]["Attributes"]["AppliedDateTime"] = "2026-11-25T18:00:00.000Z"
    upload(signed_in, json.dumps(changed).encode())  # CurrentSettings.json alone, no ZIP
    process()
    latest = sorted(rows(alice, FileUpload), key=lambda u: u.pk)[-1]
    assert latest.status == "done", latest.error
    assert latest.files_changed == 1
    assert len(rows(alice, RawRecord, data_type="settings")) == 2
    assert [d.external_id for d in rows(alice, SourceDevice)] == [SERIAL]


@pytest.mark.django_db
def test_str_edf_alone(signed_in, alice, temp_dir):
    upload(signed_in, sd_card(days=5)["STR.edf"])
    process()
    [up] = rows(alice, FileUpload)
    assert up.status == "done", up.error
    assert len(rows(alice, RawRecord, data_type="daily")) == 5


@pytest.mark.django_db
def test_first_upload_must_name_the_device(signed_in, alice, temp_dir):
    upload(signed_in, sd_card()["SETTINGS/CurrentSettings.json"])
    process()
    [up] = rows(alice, FileUpload)
    assert up.status == "failed" and "name the device" in up.error
    assert rows(alice, RawRecord) == [] and rows(alice, RawFile) == []


@pytest.mark.django_db
def test_day_folders_of_another_device_are_refused(signed_in, alice, temp_dir):
    upload(signed_in, zip_bytes(sd_card()))
    process()
    upload(signed_in, zip_bytes(day_folders(sd_card(serial="00000000002", days=5), "20261105")))
    process()
    latest = sorted(rows(alice, FileUpload), key=lambda u: u.pk)[-1]
    assert latest.status == "failed" and "not registered" in latest.error


# --- Devices ---------------------------------------------------------------------------

SECOND = "00000000002"
THIRD = "00000000003"


def add_device(client, serial=""):
    return client.post(reverse("sources:device_add", args=["resmed"]), {"external_id": serial})


def remove_device(client, device, data=None):
    return client.post(reverse("sources:device_remove", args=["resmed", device.pk]), {"data": data} if data else {})


def devices(user):
    return sorted(rows(user, SourceDevice), key=lambda d: d.pk)


def last_upload(user):
    return sorted(rows(user, FileUpload), key=lambda u: u.pk)[-1]


@pytest.mark.django_db
def test_first_upload_registers_its_device(signed_in, alice, temp_dir):
    upload(signed_in, zip_bytes(sd_card()))
    process()
    [device] = devices(alice)
    assert device.external_id == SERIAL and device.label == "AirSense 11 AutoSet" and device.last_upload_at
    page = source_page(signed_in, "resmed")
    assert SERIAL in page and "AirSense 11 AutoSet" in page
    assert reverse("sources:device_add", args=["resmed"]) in page
    assert reverse("sources:device_remove", args=["resmed", device.pk]) in page


@pytest.mark.django_db
def test_unregistered_device_is_refused_until_added(signed_in, alice, temp_dir):
    upload(signed_in, zip_bytes(sd_card()))
    process()
    upload(signed_in, zip_bytes(sd_card(serial=SECOND, days=2)))
    process()
    assert last_upload(alice).status == "failed" and "not registered" in last_upload(alice).error

    assert add_device(signed_in, SECOND).status_code == 302
    upload(signed_in, zip_bytes(sd_card(serial=SECOND, days=2)))
    process()
    assert last_upload(alice).status == "done", last_upload(alice).error
    upload(signed_in, zip_bytes(sd_card(days=4)))  # the first device still works
    process()
    assert last_upload(alice).status == "done", last_upload(alice).error
    daily = rows(alice, RawRecord, data_type="daily")
    assert {r.external_account_id for r in daily} == {SERIAL, SECOND} and len(daily) == 4 + 2
    assert len(rows(alice, RawFile, path="STR.edf")) == 2


@pytest.mark.django_db
def test_free_slot_takes_the_next_new_device(signed_in, alice, temp_dir):
    upload(signed_in, zip_bytes(sd_card()))
    process()
    add_device(signed_in, "")
    assert [d.external_id for d in devices(alice)] == [SERIAL, ""]
    upload(signed_in, zip_bytes(sd_card(serial=SECOND)))
    process()
    assert [d.external_id for d in devices(alice)] == [SERIAL, SECOND]
    upload(signed_in, zip_bytes(sd_card(serial=THIRD)))  # the slot is used up
    process()
    assert last_upload(alice).status == "failed"


@pytest.mark.django_db
def test_adding_needs_fresh_login_and_valid_unique_ids(client, alice, temp_dir):
    login(client, "alice@example.com")
    assert add_device(client, SECOND).url.startswith(reverse("account_reauthenticate"))
    reauthenticate(client)
    form, done = reverse("sources:device_add", args=["resmed"]), reverse("sources:detail", args=["resmed"])
    for bad in ["with space", "x" * 65, "<script>"]:
        assert add_device(client, bad).url == form  # back to the question
    assert add_device(client, SECOND).url == done
    assert add_device(client, SECOND).url == form  # already registered
    assert add_device(client, "").url == done
    assert add_device(client, "").url == form  # one free slot at most
    told = client.post(
        "/api/v1/sources/resmed/ask/device-add", {"values": {"external_id": SECOND}}, content_type="application/json"
    ).json()
    assert told["next"] == "" and told["page"]["form"]["fields"][0]["errors"]  # said at the field
    assert [d.external_id for d in devices(alice)] == [SECOND, ""]


@pytest.mark.django_db
def test_settings_alone_with_several_devices_need_a_choice(signed_in, alice, temp_dir):
    upload(signed_in, zip_bytes(sd_card()))
    process()
    add_device(signed_in, SECOND)
    upload(signed_in, zip_bytes(sd_card(serial=SECOND)))
    process()
    settings_file = sd_card()["SETTINGS/CurrentSettings.json"]
    changed = json.loads(settings_file)
    changed["FlowGenerator"]["SettingProfiles"]["Attributes"]["AppliedDateTime"] = "2026-11-30T18:00:00.000Z"
    upload(signed_in, json.dumps(changed).encode())
    process()
    assert last_upload(alice).status == "failed" and "choose the device" in last_upload(alice).error

    assert 'name="device_hint"' in signed_in.get(reverse("sources:upload", args=["resmed"])).content.decode()
    signed_in.post(
        reverse("sources:upload", args=["resmed"]),
        {
            "device_tz": TZ,
            "device_hint": SECOND,
            "archive": SimpleUploadedFile("CurrentSettings.json", json.dumps(changed).encode()),
        },
    )
    process()
    assert last_upload(alice).status == "done", last_upload(alice).error
    [record] = rows(alice, RawRecord, data_type="settings", source_key="2026-11-30T18:00:00.000Z")
    assert record.external_account_id == SECOND


@pytest.mark.django_db
def test_removing_a_device_keeps_or_deletes_only_its_data(signed_in, alice, temp_dir):
    upload(signed_in, zip_bytes(sd_card()))
    process()
    add_device(signed_in, SECOND)
    upload(signed_in, zip_bytes(sd_card(serial=SECOND, days=2)))
    process()
    first, second = devices(alice)

    asked = remove_device(signed_in, second)
    assert asked.url == reverse("sources:device_remove", args=["resmed", second.pk])  # no choice made: nothing happens
    assert SECOND in source_question(signed_in, "resmed", "device-remove", str(second.pk))["text"]
    assert len(devices(alice)) == 2
    assert remove_device(signed_in, second, "delete").status_code == 302
    assert {r.external_account_id for r in rows(alice, RawRecord)} == {SERIAL}
    assert {f.external_account_id for f in rows(alice, RawFile)} == {SERIAL}

    assert remove_device(signed_in, first, "keep").status_code == 302
    assert devices(alice) == [] and rows(alice, RawRecord)  # data kept
    upload(signed_in, zip_bytes(sd_card()))  # no device left: the next upload registers it again
    process()
    assert last_upload(alice).status == "done" and len(devices(alice)) == 1


@pytest.mark.django_db
def test_removing_needs_fresh_login(client, alice, temp_dir):
    login(client, "alice@example.com")
    reauthenticate(client)
    upload(client, zip_bytes(sd_card()))
    process()
    [device] = devices(alice)
    client.logout()
    login(client, "alice@example.com")
    assert remove_device(client, device, "delete").url.startswith(reverse("account_reauthenticate"))
    assert len(devices(alice)) == 1


@pytest.mark.django_db
def test_device_pages_only_for_file_sources(signed_in, alice, make_user, temp_dir):
    assert signed_in.get(reverse("sources:device_add", args=["demo"])).status_code == 404
    upload(signed_in, zip_bytes(sd_card()))
    process()
    [device] = devices(alice)
    # Another user cannot remove (or even see) it.
    from django.test import Client

    _bob, other = make_user("bob@example.com"), Client()
    login(other, "bob@example.com")
    reauthenticate(other)
    assert remove_device(other, device, "delete").status_code == 404
    assert len(devices(alice)) == 1


@pytest.mark.django_db
def test_switched_off_data_types_are_neither_kept_nor_imported(signed_in, alice, temp_dir):
    """ADR-0030: the large recordings switched off; the next card keeps none of
    them, the rest as before. Deleting the already stored ones afterwards."""
    upload(signed_in, zip_bytes(sd_card(days=1)))
    process()
    assert rows(alice, RawRecord, data_type="recordings")
    response = signed_in.post(reverse("sources:delete_type_data", args=["resmed", "recordings"]), {"confirm": "on"})
    assert response.status_code == 302 and rows(alice, RawRecord, data_type="recordings")  # still on: refused
    on = [name for name in ("daily", "sessions", "settings", "device", "night")]
    signed_in.post(reverse("sources:data_types", args=["resmed"]), {"on": on})
    [conn] = rows(alice, SourceConnection)
    assert conn.switched_off == ["recordings"]
    page = source_page(signed_in, "resmed")
    assert reverse("sources:delete_type_data", args=["resmed", "recordings"]) in page  # offered once switched off
    assert reverse("sources:delete_type_data", args=["resmed", "daily"]) not in page
    signed_in.post(reverse("sources:delete_type_data", args=["resmed", "recordings"]), {"confirm": "on"})
    assert not rows(alice, RawRecord, data_type="recordings") and rows(alice, RawRecord, data_type="daily")
    source = registry.get("resmed")
    assert not [f for f in rows(alice, RawFile) if source.data_type_of_file(f.path) == "recordings"]
    kept = len(rows(alice, RawFile))

    upload(signed_in, zip_bytes(sd_card(days=2)))  # a newer card
    process()
    assert not rows(alice, RawRecord, data_type="recordings")
    assert not [f for f in rows(alice, RawFile) if source.data_type_of_file(f.path) == "recordings"]
    assert len(rows(alice, RawFile)) > kept  # the new night's other files are kept
