"""
request, 2026-12-17: "Ich möchte weiterhin die Möglichkeit haben den Assistent zu stoppen, sowie kamerabilder
hochzuladen (entweder direkt per Kamera, aber auch aus der Galerie)". With the fake provider of test_assistant: no
request leaves kindly; the photos are drawn here, synthetic.
"""

import io

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image

from assistant import providers, service
from assistant.crypto import unseal
from assistant.models import Message
from conftest import db_role
from core.rls import subject_context
from test_assistant import _with_key, _work, client, fake, sam  # noqa: F401 - fixtures

pytestmark = pytest.mark.django_db


def photo(width=3000, height=2000, fmt="JPEG") -> SimpleUploadedFile:
    """A synthetic photo with what a camera writes into it: the device and the place."""
    picture = Image.new("RGB", (width, height), (40, 120, 90))
    exif = Image.Exif()
    exif[0x010F] = "SyntheticCam"  # Make
    exif[0x8825] = {2: (52.0, 31.0, 0.0)}  # GPS
    out = io.BytesIO()
    picture.save(out, fmt, exif=exif.tobytes()) if fmt == "JPEG" else picture.save(out, fmt)
    return SimpleUploadedFile(f"photo.{fmt.lower()}", out.getvalue(), content_type=f"image/{fmt.lower()}")


def test_a_photo_goes_along_smaller_and_without_what_the_camera_kept(client, sam, fake):  # noqa: F811
    _with_key(client)
    sent = client.post(reverse("assistant:send"), {"text": "", "image": [photo(), photo(800, 600, "PNG")]}).json()
    question = sent["messages"][0]
    assert question["images"] == 2 and question["text"] == ""
    with subject_context(sam.subject_id):
        kept = unseal(Message.objects.get(uid=question["id"]))["images"]
    shown = client.get(reverse("assistant:picture", args=[question["id"], 0]))
    assert shown["Content-Type"] == "image/jpeg" and shown["Cache-Control"].startswith("private")
    with Image.open(io.BytesIO(shown.content)) as picture:
        assert max(picture.size) == 1568 and picture.format == "JPEG"
        assert not picture.getexif()  # neither device nor place
    assert len(kept) == 2
    assert client.get(reverse("assistant:picture", args=[question["id"], 2])).status_code == 404
    from assistant.export import assistant

    with subject_context(sam.subject_id):
        exported = assistant(sam)
    assert [len(c.get("photos_jpeg_base64", [])) for c in exported["chat"]] == [2, 0]  # the photos are hers too

    _work()
    history = fake.calls[-1]["history"]
    assert history[-1]["content"] == "(photo)" and len(history[-1]["images"]) == 2

    # the photos go to Anthropic as pictures before the words
    content = providers._anthropic_content(history[-1])
    assert [c["type"] for c in content] == ["image", "image", "text"]
    assert content[0]["source"]["media_type"] == "image/jpeg"
    assert providers._openai_content(history[-1])[0]["type"] == "input_image"


def test_what_is_no_picture_is_refused(client, sam, fake):  # noqa: F811
    _with_key(client)
    fake_photo = SimpleUploadedFile("photo.jpg", b"%PDF-1.4 not a picture", content_type="image/jpeg")
    refused = client.post(reverse("assistant:send"), {"text": "Schau", "image": [fake_photo]})
    assert refused.status_code == 400
    with subject_context(sam.subject_id):
        assert not Message.objects.exists()


def test_another_persons_photo_is_not_shown(client, sam, fake, make_user):  # noqa: F811
    _with_key(client)
    sent = client.post(reverse("assistant:send"), {"text": "Hier", "image": [photo(400, 300)]}).json()
    from test_sharing import signed_in

    other = make_user("other@example.com")
    assert other
    assert signed_in("other@example.com").get(
        reverse("assistant:picture", args=[sent["messages"][0]["id"], 0])
    ).status_code in (403, 404)


def test_the_person_stops_an_answer_while_it_is_written(client, sam, fake, monkeypatch):  # noqa: F811
    _with_key(client)
    monkeypatch.setattr(service, "STOP_LOOK", 0)

    def script(tools, on_text):
        on_text("Ich schaue mir")
        with subject_context(sam.subject_id):  # the person presses stop (views.stop) meanwhile
            Message.objects.filter(role=Message.ASSISTANT, status=Message.RUNNING).update(error=service.STOP)
        on_text("Ich schaue mir deinen Schlaf an")
        raise AssertionError("not reached: the answer ends at the stop")

    fake.script = script
    client.post(reverse("assistant:send"), {"text": "Wie schlafe ich?"})
    _work()
    shown = client.get(reverse("assistant:state")).json()["messages"][-1]
    assert shown["status"] == "done" and shown["stopped"] and shown["text"] == "Ich schaue mir deinen Schlaf an"

    # the next answer knows where it was stopped
    fake.script = None
    client.post(reverse("assistant:send"), {"text": "Weiter"})
    _work()
    assert "stopped this answer" in fake.calls[-1]["history"][-2]["content"]


def test_a_waiting_answer_is_not_written_once_stopped(client, sam, fake):  # noqa: F811
    _with_key(client)
    client.post(reverse("assistant:send"), {"text": "Wie schlafe ich?"})
    assert client.post(reverse("assistant:stop")).json() == {"stopped": 1}
    with db_role("kindly_worker"):
        assert service.process_pending() == 0
    assert not fake.calls
    shown = client.get(reverse("assistant:state")).json()["messages"][-1]
    assert shown["status"] == "done" and shown["stopped"]
    assert client.post(reverse("assistant:send"), {"text": "Neue Frage"}).status_code == 200  # the chat goes on
