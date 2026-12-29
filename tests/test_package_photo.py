"""
A photo of the package (ADR-0064): only JPEG/PNG, without metadata, smaller,
encrypted, only for the person. All images synthetic.
"""

import io

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image

from conftest import med_form, meds_page
from core.rls import subject_context
from meds.models import Medication, MedicationPhoto
from test_sharing import signed_in

pytestmark = pytest.mark.django_db


def _jpeg(width=3000, height=2000) -> bytes:
    image = Image.new("RGB", (width, height), (200, 30, 30))
    exif = Image.Exif()
    exif[0x010F] = "Synthetic camera"  # Make
    out = io.BytesIO()
    image.save(out, "JPEG", exif=exif)
    return out.getvalue()


@pytest.fixture
def client(make_user):
    make_user("alice@example.com", modules=["diary", "visit", "meds"])
    return signed_in("alice@example.com")


def _add(client, data: bytes, name="package.jpg"):
    return client.post(
        reverse("meds:index"),
        {
            "action": "add",
            "name": "Synthetic D3",
            "time": ["08:00"],
            "form": "tablet",
            "kind": "supplement",
            "photo": SimpleUploadedFile(name, data, content_type="image/jpeg"),
        },
    )


def test_a_photo_is_stored_smaller_without_metadata_and_encrypted(client, make_user):
    alice = __import__("accounts.models", fromlist=["User"]).User.objects.get(email="alice@example.com")
    _add(client, _jpeg())
    with subject_context(alice.subject_id):
        photo = MedicationPhoto.objects.get()
        assert b"\xff\xd8\xff" not in bytes(photo.content)[:3]  # encrypted
    response = client.get(reverse("meds:photo", args=[photo.uid]))
    assert response["Content-Type"] == "image/jpeg" and response["Cache-Control"] == "private, no-store"
    image = Image.open(io.BytesIO(response.content))
    assert max(image.size) == 1600 and not image.getexif()
    assert f'"photo": "{reverse("meds:photo", args=[photo.uid])}"' in meds_page(client, "supplement")


def test_not_a_picture_is_refused_but_the_entry_kept(client):
    response = _add(client, b"%PDF-1.4 synthetic", name="x.pdf")
    assert response.status_code == 302
    page = meds_page(client, "supplement")
    assert "Synthetic D3" in page and "Foto konnte nicht gelesen werden" in page


def test_replace_and_remove(client):
    alice = __import__("accounts.models", fromlist=["User"]).User.objects.get(email="alice@example.com")
    _add(client, _jpeg(400, 300))
    with subject_context(alice.subject_id):
        med = Medication.objects.get()
        first = MedicationPhoto.objects.get().uid
    edit = {
        "action": "edit",
        "uid": str(med.uid),
        "name": "Synthetic D3",
        "time": ["08:00"],
        "form": "tablet",
        "kind": "supplement",
    }
    client.post(reverse("meds:index"), {**edit, "photo": SimpleUploadedFile("b.jpg", _jpeg(300, 400), "image/jpeg")})
    with subject_context(alice.subject_id):
        assert MedicationPhoto.objects.get().uid != first
    assert '"photo": "/' in med_form(client, med.uid)  # the form offers to remove it
    client.post(reverse("meds:index"), {**edit, "photo_remove": "on"})
    with subject_context(alice.subject_id):
        assert not MedicationPhoto.objects.exists()


def test_only_the_person_sees_the_photo(client, make_user):
    alice = __import__("accounts.models", fromlist=["User"]).User.objects.get(email="alice@example.com")
    _add(client, _jpeg(400, 300))
    with subject_context(alice.subject_id):
        uid = MedicationPhoto.objects.get().uid
    make_user("bob@example.com")
    assert signed_in("bob@example.com").get(reverse("meds:photo", args=[uid])).status_code == 404
