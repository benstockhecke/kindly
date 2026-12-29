"""
Dividing one's energy (Zielgruppen Z7, ADR-0129). Synthetic data only.
"""

from datetime import date, datetime, time, timedelta
from types import SimpleNamespace

import pytest
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from conftest import app_page, login

pytestmark = pytest.mark.django_db(databases=["default", "data"])


def _person(make_user):
    from modules import service

    user = make_user("energy@example.com", modules=["diary"], view_mode="simple")
    service.add_package(user, "energy")
    client = Client()
    login(client, "energy@example.com")
    return user, client


def _pulse(user, day: date, bpm_by_hour: dict):
    """A Garmin heart rate record of a day: a value every two minutes."""
    from sources.models import RawRecord
    from sources.sync import payload_hash

    start = int(datetime.combine(day, time(0), tzinfo=timezone.get_current_timezone()).timestamp() * 1000)
    values = [[start + m * 60000, bpm_by_hour.get(m // 60, 70)] for m in range(0, 24 * 60, 2)]
    payload = {"calendarDate": day.isoformat(), "heartRateValues": values}
    from conftest import db_role

    with db_role("kindly_worker"):  # as the import worker writes it
        RawRecord.objects.create(
            subject_id=user.subject_id,
            source="garmin",
            external_account_id="x",
            data_type="heart_rate",
            source_key=day.isoformat(),
            payload=payload,
            payload_sha256=payload_hash(payload),
            first_seen_at=timezone.now(),
            last_seen_at=timezone.now(),
        )


def test_one_tap_and_the_minutes_above_the_own_limit(make_user, settings):
    from core.rls import subject_context
    from energy.service import course
    from health.models import Observation

    user, client = _person(make_user)
    page = app_page(client, "energy:index", "/api/v1/energy")
    assert '"levels": [{"value": 0' in page and '"value": 100' in page  # five large steps, one tap, nothing required
    assert client.post("/api/v1/energy", {"energy": 75}, content_type="application/json").json()["saved"] is True
    assert client.post("/api/v1/energy", {"energy": 33}, content_type="application/json").json()["said"] == []
    client.post(reverse("energy:index"), {"energy": "25"})
    client.post(reverse("energy:index"), {"action": "limit", "limit": "110"})
    today = timezone.localdate()
    with subject_context(user.subject_id):
        assert Observation.objects.filter(subject_id=user.subject_id, concept_id="kindly:mind.energy").exists()
        _pulse(user, today, {9: 120, 10: 125})  # two hours above 110
        found = course(user.subject_id, today)
    assert found["limit"] == 110 and found["rows"][0]["above"] == 120
    shown = client.get("/api/v1/energy").json()
    assert shown["limit"] == 110 and shown["rows"][0]["above"] == "120" and shown["hint"] is False
    assert client.put("/api/v1/energy/limit", {"limit": 30}, content_type="application/json").json()["saved"] is False
    assert not settings.KINDLY_PACING_HINTS


def test_the_days_after_big_strain_and_the_hint_only_with_the_switch(make_user, settings):
    from core.rls import subject_context
    from energy.service import after_big, hint
    from health.own import save
    from mind import diary
    from mind.topics import MOMENT

    user, client = _person(make_user)
    today = timezone.localdate()
    with subject_context(user.subject_id):
        for i in range(1, 50):
            day = today - timedelta(days=i)
            big = i % 7 == 1
            save(
                SimpleNamespace(user=user),
                "activity",
                {"loinc:41950-7": 14000 if big else 4000},
                datetime.combine(day, time(20)),
                warn=False,
            )
            after = (i + 1) % 7 == 1  # the day after a big one
            diary.save(
                user.subject_id,
                kind=MOMENT,
                moment=datetime.combine(day, time(19)),
                ratings={"general.energy": 20 if after else 60},
                texts={},
            )
        assert after_big(user.subject_id, today)
        assert hint(user.subject_id, today) is False
        settings.KINDLY_PACING_HINTS = True
        assert hint(user.subject_id, today) is True
    assert client.get("/api/v1/energy").json()["hint"] is True  # the page then says: perhaps less does you good
