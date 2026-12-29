"""Profile, settings menu and greeting (ADR-0032)."""

import struct
import zlib
from datetime import datetime

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from accounts import picture
from accounts.models import ProfilePicture
from conftest import login, start_page
from test_sources_ui import reauthenticate

pytestmark = pytest.mark.django_db

PLACE = b"GPS 52.5200 13.4050 synthetic place"


def jpeg() -> bytes:
    """A tiny synthetic JPEG: APP0 (kept), APP1 with "where" (removed), a
    comment (removed), a quantisation table (kept), the scan."""

    def seg(marker, body):
        return b"\xff" + bytes([marker]) + struct.pack(">H", len(body) + 2) + body

    return (
        b"\xff\xd8"
        + seg(0xE0, b"JFIF\x00\x01\x01")
        + seg(0xE1, b"Exif\x00\x00" + PLACE)
        + seg(0xFE, PLACE)
        + seg(0xDB, b"\x00" + bytes(64))
        + seg(0xDA, b"\x01\x01\x00\x00\x3f\x00")
        + b"\x12\x34"
        + b"\xff\xd9"
    )


def png() -> bytes:
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0))
        + chunk(b"tEXt", b"Location\x00" + PLACE)
        + chunk(b"eXIf", PLACE)
        + chunk(b"IDAT", zlib.compress(b"\x00\x00"))
        + chunk(b"IEND", b"")
    )


def webp() -> bytes:
    def chunk(kind, body):
        return kind + struct.pack("<I", len(body)) + body + (b"\x00" if len(body) % 2 else b"")

    body = (
        b"WEBP" + chunk(b"VP8X", bytes([0x08]) + bytes(9)) + chunk(b"VP8L", b"\x2f" + bytes(4)) + chunk(b"EXIF", PLACE)
    )
    return b"RIFF" + struct.pack("<I", len(body)) + body


@pytest.mark.parametrize("make", [jpeg, png, webp])
def test_picture_keeps_the_image_and_drops_where_and_when(make):
    data, content_type = picture.clean(make())
    assert PLACE not in data and content_type.startswith("image/")
    assert picture.kind_of(data) == picture.kind_of(make())  # still the same kind of picture


def test_webp_header_no_longer_announces_exif():
    data, _ = picture.clean(webp())
    assert data[20] & 0x08 == 0 and struct.unpack("<I", data[4:8])[0] == len(data) - 8


@pytest.mark.parametrize(
    "data",
    [
        b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>",
        b"GIF89a",
        b"plain text",
        b"\xff\xd8\xff\xe1\xff\xff",
    ],
)
def test_only_jpeg_png_and_webp_are_taken(data):
    with pytest.raises(picture.PictureError):
        picture.clean(data)


def test_too_large_picture_is_refused():
    with pytest.raises(picture.PictureError):
        picture.clean(b"\xff\xd8\xff" + bytes(picture.MAX_BYTES))


def test_profile_name_picture_and_greeting(client, make_user):
    alice = make_user("alice@example.com")
    make_user("bob@example.com")
    login(client, "alice@example.com")
    page = start_page(client)
    assert 'class="profile-menu"' in page and ">A<" in page  # the initial of the email, no picture yet
    head = page.split("<main", 1)[0]
    assert reverse("account_email") not in head and reverse("mfa_index") not in head  # in the settings menu now

    response = client.post(
        reverse("personal_settings"),
        {"first_name": "Alex", "language": "de", "picture": SimpleUploadedFile("me.jpg", jpeg(), "image/jpeg")},
    )
    assert response.status_code == 302
    stored = ProfilePicture.objects.get(user=alice)
    assert PLACE not in bytes(stored.data) and stored.content_type == "image/jpeg"
    shown = client.get(reverse("profile_picture"))
    assert shown["Content-Type"] == "image/jpeg" and "sandbox" in shown["Content-Security-Policy"]
    assert PLACE not in shown.content

    page = start_page(client)
    assert reverse("profile_picture") in page and "Alex" in page
    assert any(
        g in page for g in ("Guten Morgen, Alex", "Hallo, Alex", "Guten Abend, Alex", "Schön, dass du da bist, Alex")
    )

    settings_page = client.get(reverse("personal_settings")).content.decode()
    assert 'class="settings-nav"' in settings_page and 'aria-current="page"' in settings_page
    assert 'class="settings-nav"' in client.get(reverse("account_change_password")).content.decode()  # allauth, too

    other = client.__class__()
    login(other, "bob@example.com")
    assert other.get(reverse("profile_picture")).status_code == 404  # only one's own, and bob has none

    refused = client.post(
        reverse("personal_settings"),
        {"first_name": "Alex", "language": "de", "picture": SimpleUploadedFile("x.svg", b"<svg/>", "image/svg+xml")},
    )
    assert refused.status_code == 200 and ProfilePicture.objects.filter(user=alice).exists()
    client.post(reverse("personal_settings"), {"first_name": "Alex", "language": "de", "remove_picture": "on"})
    assert not ProfilePicture.objects.filter(user=alice).exists()


def test_export_contains_the_profile(client, make_user):
    from conftest import exported

    alice = make_user("alice@example.com")
    login(client, "alice@example.com")
    client.post(
        reverse("personal_settings"),
        {"first_name": "Alex", "language": "de", "picture": SimpleUploadedFile("me.png", png(), "image/png")},
    )
    reauthenticate(client)
    data, _ = exported(client, alice)
    assert data["account"]["name"] == "Alex"
    assert data["account"]["profile_picture"].startswith("data:image/png;base64,")


def test_greeting_by_the_time_of_day():
    from home.views import greeting

    class Person:
        first_name = "Alex"

    assert str(greeting(Person, datetime(2026, 12, 3, 7))).endswith("Alex")
    nameless = Person()
    nameless.first_name = ""
    assert "%" not in str(greeting(nameless, datetime(2026, 12, 3, 20)))
