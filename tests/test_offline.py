"""
Offline use (ADR-0163): the server knows the person's devices and takes an entry made without a network only once;
it never sees a key of a device. Signing out deletes what the site keeps in the browser. The shell shown without a
network holds no data of a person.
"""

import json
import uuid
from datetime import timedelta

from django.test import Client
from django.urls import reverse
from django.utils import timezone

from conftest import login

DEVICE = "6a1f1f6e-6f2b-4f8e-9a3c-7d2e2c1b9a10"


def _boot(html: str) -> dict:
    return json.loads(html.split('id="app-boot" type="application/json">', 1)[1].split("</script>", 1)[0])


def test_a_person_sets_up_devices_and_removes_them(client, make_user):
    make_user("alice@example.com")
    login(client, "alice@example.com")
    url = "/api/v1/offline/devices"
    assert client.get(f"{url}/{DEVICE}").json() == {"state": "unknown"}
    added = client.post(url, {"device": DEVICE, "label": "iPhone · Safari"}, content_type="application/json")
    assert added.json() == {"state": "ok"}
    assert client.get(f"{url}/{DEVICE}").json() == {"state": "ok"}
    listed = client.get(url).json()
    assert [d["label"] for d in listed] == ["iPhone · Safari"] and listed[0]["device"] == DEVICE
    removed = client.delete(f"{url}/{DEVICE}").json()
    assert removed["saved"] and removed["said"][0]["text"].startswith("Entfernt.")
    assert client.get(f"{url}/{DEVICE}").json() == {"state": "removed"}  # the device deletes at its next contact
    assert client.post(url, {"device": DEVICE}, content_type="application/json").json() == {"state": "removed"}
    assert client.get(url).json() == [] and client.delete(f"{url}/{DEVICE}").status_code == 404


def test_a_device_without_contact_for_30_days_leaves_the_list(client, make_user):
    from core.rls import subject_context
    from offline.models import OfflineDevice

    user = make_user("alice@example.com")
    login(client, "alice@example.com")
    client.post("/api/v1/offline/devices", {"device": DEVICE}, content_type="application/json")
    with subject_context(user.subject_id):
        OfflineDevice.objects.update(seen_at=timezone.now() - timedelta(days=31))
    assert client.get("/api/v1/offline/devices").json() == []  # its copy cannot be opened any more


def test_devices_are_the_persons_own(client, make_user):
    make_user("alice@example.com")
    make_user("bob@example.com")
    login(client, "alice@example.com")
    client.post("/api/v1/offline/devices", {"device": DEVICE}, content_type="application/json")
    other = Client()
    login(other, "bob@example.com")
    assert other.get(f"/api/v1/offline/devices/{DEVICE}").json() == {"state": "unknown"}
    assert other.get("/api/v1/offline/devices").json() == []
    assert other.delete(f"/api/v1/offline/devices/{DEVICE}").status_code == 404
    assert client.get(f"/api/v1/offline/devices/{DEVICE}").json() == {"state": "ok"}


def test_only_a_persons_own_area_uses_it(client, make_user):
    doc = make_user("doc@example.com", kind="professional")
    doc.review = "approved"
    doc.save()
    login(client, "doc@example.com")
    assert client.get("/api/v1/offline/devices").status_code in (302, 404)  # never offered to a professional
    shell = client.get(reverse("offline_setup"))
    assert shell.status_code == 302  # the professional's list of pages has no room for it (ADR-0141)


def test_an_entry_made_without_a_network_is_taken_once(client, make_user):
    from datetime import date

    from mind import diary

    user = make_user("alice@example.com")
    login(client, "alice@example.com")
    once = str(uuid.uuid4())
    body = {"ratings": {"general.mood": 60}, "at": "2026-12-11T09:30"}

    def send(key=once):
        return client.post("/api/v1/mind/moment", body, content_type="application/json", headers={"X-Kindly-Once": key})

    first = send()
    assert first.status_code == 200 and first.json()["saved"] is True and "repeated" not in first.json()
    again = send()  # the answer got lost, the device sends it again
    assert again.json() == {"saved": True, "said": [], "repeated": True}
    from core.rls import subject_context

    with subject_context(user.subject_id):
        found = diary.on_day(user.subject_id, date(2026, 12, 11))
    assert len(found) == 1  # taken once
    at = timezone.localtime(found[0]["record"].occurred_at)
    assert at.strftime("%Y-%m-%d %H:%M") == "2026-12-11 09:30"  # its own time, not the time of sending
    assert send(str(uuid.uuid4())).json().get("repeated") is None  # another entry: taken
    assert send("not-an-id").status_code == 400


def test_a_refused_entry_is_not_noted_as_taken(client, make_user):
    make_user("alice@example.com")
    login(client, "alice@example.com")
    once = str(uuid.uuid4())
    path = f"/api/v1/meds/{uuid.uuid4()}/taken"
    body = {"slot": "08:00", "day": "2026-12-11"}
    for _attempt in range(2):
        refused = client.post(path, body, content_type="application/json", headers={"X-Kindly-Once": once})
        assert refused.status_code == 404  # not a medication of hers: said each time, never "taken"


def test_signing_out_deletes_what_the_site_keeps_in_the_browser(client, make_user):
    make_user("alice@example.com")
    login(client, "alice@example.com")
    out = client.post(reverse("account_logout"))
    assert out.status_code in (200, 302) and out["Clear-Site-Data"] == '"storage"'
    assert "Clear-Site-Data" not in client.get(reverse("account_login"))


def test_the_offline_shell_holds_no_data_of_a_person(client, make_user):
    make_user("alice@example.com")
    login(client, "alice@example.com")
    page = client.get(reverse("offline_app"))
    html = page.content.decode()
    assert page.status_code == 200 and "no-store" in page["Cache-Control"]
    boot = _boot(html)
    assert boot["offline"] is True and boot["csrf"] == "" and boot["account"] == "" and boot["frame"] == "offline"
    assert "alice" not in html and "axis-setup" not in html and "csrfmiddlewaretoken" not in html
    assert 'type="module" src="/static/app/assets/main-' in html and "chartkit.js" in html
    assert Client().get(reverse("offline_app")).status_code == 200  # the same for everybody


def test_the_shell_tells_the_app_whether_and_for_which_account(client, make_user):
    make_user("alice@example.com")
    make_user("bob@example.com")
    login(client, "alice@example.com")
    first = _boot(client.get(reverse("offline_setup")).content.decode())
    assert first["offline_use"] is True and len(first["account"]) == 24 and first["frame"] == "offline-setup"
    assert _boot(client.get(reverse("offline_setup")).content.decode())["account"] == first["account"]  # stable
    other = Client()
    login(other, "bob@example.com")
    assert _boot(other.get(reverse("offline_setup")).content.decode())["account"] != first["account"]


def test_the_medications_bring_the_plan_of_the_next_days(client, make_user):
    make_user("alice@example.com")
    login(client, "alice@example.com")
    client.post(
        reverse("meds:index"),
        {"action": "add", "name": "Synthetol", "strength": "50 mg", "form": "tablet", "dose": "1", "time": ["08:00"]},
    )
    page = client.get("/api/v1/meds?only=medication").json()
    today = timezone.localdate()
    assert [d["day"] for d in page["ahead"]] == [str(today + timedelta(days=n)) for n in range(1, 8)]
    assert all(d["plan"] and d["plan"][0]["state"] == "open" for d in page["ahead"])
