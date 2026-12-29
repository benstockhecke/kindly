"""
Everyday life and focus (Zielgruppen Z6, ADR-0128). Synthetic data only.
"""

from datetime import datetime, time, timedelta
from types import SimpleNamespace

import pytest
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from conftest import app_page, login, report_page

pytestmark = pytest.mark.django_db(databases=["default", "data"])


def _person(make_user):
    from core.rls import subject_context
    from meds import service as meds
    from modules import service

    user = make_user("focus@example.com", modules=["diary"], view_mode="simple")
    service.add_package(user, "adhd")
    with subject_context(user.subject_id):
        med = meds.save(
            user.subject_id,
            None,
            {
                "name": "Synthophen",
                "strength": "10 mg",
                "dose": "1",
                "reason": "",
                "note": "",
                "form": "tablet",
                "times": ["08:00"],
                "as_needed": False,
                "remind": False,
            },
        )
    client = Client()
    login(client, "focus@example.com")
    return user, client, med


def test_the_day_and_the_medication_times_next_to_the_values_without_rating(make_user, settings):
    from core.rls import subject_context
    from health.own import save
    from meds.models import TAKEN
    from meds.service import record

    user, client, med = _person(make_user)
    today = timezone.localdate()
    with subject_context(user.subject_id):
        record(med, TAKEN, today, "08:00")
        save(SimpleNamespace(user=user), "sleep", {"loinc:93832-4": 7.0}, datetime.combine(today, time(7)), warn=False)
    page = app_page(client, "focus:index", "/api/v1/focus")
    assert "Synthophen" in page and "08:00" in page and "7 h" in page
    assert '"compare": []' in page and not settings.KINDLY_MED_EFFECT_VIEWS
    today_widget = next(w for w in client.get("/api/v1/home/start").json()["widgets"] if w["type"] == "today")
    assert reverse("focus:index") in [link["href"] for link in today_widget["body"]["daily"]]


def test_with_the_switch_days_with_and_without_side_by_side(make_user, settings):
    from core.rls import subject_context
    from focus.service import with_and_without
    from health.own import save
    from meds.models import TAKEN
    from meds.service import record

    settings.KINDLY_MED_EFFECT_VIEWS = True
    user, client, med = _person(make_user)
    today = timezone.localdate()
    with subject_context(user.subject_id):
        for i in range(1, 30):
            day = today - timedelta(days=i)
            if i % 2:
                record(med, TAKEN, day, "08:00")
            save(
                SimpleNamespace(user=user), "sleep", {"loinc:93832-4": 7.0}, datetime.combine(day, time(7)), warn=False
            )
        found = with_and_without(user.subject_id, today)
    assert found and found[0]["rows"][0]["n_with"] >= 5
    [compared] = client.get("/api/v1/focus").json()["compare"]
    assert (
        compared["rows"] and "Tage mit" in compared["rows"][0]["days"]
    )  # means only: the page says it is no assessment


def test_the_report_for_psychiatry(make_user):
    from core.rls import subject_context
    from meds.models import TAKEN
    from meds.service import record

    user, client, med = _person(make_user)
    with subject_context(user.subject_id):
        record(med, TAKEN, timezone.localdate() - timedelta(days=1), "08:00")
    page = report_page(client, "?for=psychiatry")
    assert "Bogen für die Psychiatrie" in page and "Einnahmezeiten" in page and "Synthophen" in page
