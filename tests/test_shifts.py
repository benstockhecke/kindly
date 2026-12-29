"""
Shift work (Zielgruppen Z9, ADR-0131). Synthetic data only.
"""

from datetime import datetime, time, timedelta
from types import SimpleNamespace

import pandas as pd
import pytest
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from conftest import app_page, login

pytestmark = pytest.mark.django_db(databases=["default", "data"])


def test_a_rotation_and_sleep_per_kind_of_shift(make_user):
    from core.rls import subject_context
    from health.own import save
    from modules import service
    from shifts.service import per_shift, plan

    user = make_user("shift@example.com", modules=["diary"])
    service.add_package(user, "shiftwork")
    client = Client()
    login(client, "shift@example.com")
    today = timezone.localdate()
    start = today - timedelta(days=40)
    client.post(
        reverse("shifts:index"), {"action": "rotation", "pattern": "FFSSNN--", "start": start.isoformat(), "weeks": "6"}
    )
    with subject_context(user.subject_id):
        found = plan(user.subject_id, start, start + timedelta(days=7))
        assert [found[start + timedelta(days=i)] for i in range(8)] == [
            "early",
            "early",
            "late",
            "late",
            "night",
            "night",
            "off",
            "off",
        ]
        for i in range(41):
            day = start + timedelta(days=i)
            after_night = found.get(day - timedelta(days=1)) == "night" or (i % 8) in (5, 6)
            save(
                SimpleNamespace(user=user),
                "sleep",
                {"loinc:93832-4": 5.0 if after_night else 7.5},
                datetime.combine(day, time(9)),
                warn=False,
            )
        rows = {r["key"]: r for r in per_shift(user.subject_id, today)}
    assert rows["night"]["sleep"] < rows["early"]["sleep"]
    page = app_page(client, "shifts:index", "/api/v1/shifts")
    assert '"per_shift": [{' in page and "nachts" in page
    plan = client.get("/api/v1/shifts").json()
    assert len(plan["days"]) == 21 and sum(d["today"] for d in plan["days"]) == 1
    day = plan["days"][-1]["day"]
    assert client.put("/api/v1/shifts", {"days": {day: "night"}}, content_type="application/json").json()["saved"]
    assert client.get("/api/v1/shifts").json()["days"][-1]["shift"] == "night"
    bad = client.post("/api/v1/shifts/rotation", {"pattern": "123"}, content_type="application/json").json()
    assert bad["saved"] is False


def test_the_analysis_takes_the_shift_as_context_never_as_a_value():
    from analysis.timing import SHIFT, shift

    days = pd.date_range("2026-06-01", periods=96, freq="D")
    kinds = pd.Series([[1, 1, 2, 2, 3, 3, 0, 0][i % 8] for i in range(96)], index=days, name=SHIFT)
    sleep = pd.Series(
        [5.0 if kinds.iloc[i - 1] == 3 else 7.4 + (i % 3) * 0.1 for i in range(96)],
        index=days,
        name="obs:loinc:93832-4",
    )
    found = shift(sleep, kinds, float(sleep.std()))
    assert found and found["low"] == "3"  # after night shifts


def test_shift_kind_is_left_out_of_the_search_for_connections():
    from analysis.features import CATEGORIES

    assert "obs:kindly:shift.kind" in CATEGORIES
