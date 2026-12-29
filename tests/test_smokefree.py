"""
Smoke-free (Zielgruppen Z8, ADR-0130). Synthetic data only.
"""

from datetime import datetime, time, timedelta
from types import SimpleNamespace

import pytest
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from conftest import app_page, login, start_page

pytestmark = pytest.mark.django_db(databases=["default", "data"])


def test_stop_date_cravings_and_the_course_since_without_a_counter(make_user):
    from core.rls import subject_context
    from health.own import save
    from modules import service

    user = make_user("free@example.com", modules=["diary"], view_mode="simple")
    service.add_package(user, "smokefree")
    client = Client()
    login(client, "free@example.com")
    today = timezone.localdate()
    stop = today - timedelta(days=20)
    with subject_context(user.subject_id):
        for i in range(1, 50):
            day = today - timedelta(days=i)
            save(
                SimpleNamespace(user=user),
                "vitals",
                {"loinc:40443-4": 66 if day < stop else 61},
                datetime.combine(day, time(8)),
                warn=False,
            )
    client.post(reverse("consumption:smokefree"), {"action": "stop", "day": stop.isoformat()})
    client.post(reverse("consumption:smokefree"), {"day": today.isoformat(), "craving": "4"})
    page = app_page(client, "consumption:smokefree", "/api/v1/consumption/smokefree")
    assert "61/min seitdem, 66/min in den vier Wochen davor" in page
    shown = client.get("/api/v1/consumption/smokefree").json()
    assert (
        shown["stop"]
        and shown["cravings"].endswith(" 4")
        and set(shown) == {"today", "stop", "values", "cravings", "experiment"}
    )
    assert "gespart" not in page and "Tage rauchfrei" not in page  # no counter, no savings
    assert reverse("consumption:smokefree") in start_page(client)
