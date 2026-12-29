"""
Read paths with limits (data architecture review 2026-12-08, AP 4, ADR-0115):
how many queries a page needs, and how many rows of values it reads, must not
grow with the years of data. Synthetic accounts only.
"""

from collections import Counter
from contextlib import contextmanager

import pytest
from django.db import connections

from core.rls import ensure_subject
from test_analysis import client_for, synthetic_days

pytestmark = pytest.mark.django_db


@contextmanager
def counted():
    """Queries per database, and rows read from the table of values."""
    found = {"default": 0, "data": 0, "observation_rows": 0, "sql": []}

    def watch(alias):
        def wrapper(execute, sql, params, many, context):
            result = execute(sql, params, many, context)
            found[alias] += 1
            found["sql"].append(sql)
            if alias == "data" and sql.lstrip().upper().startswith("SELECT") and 'FROM "observation"' in sql:
                found["observation_rows"] += max(context["cursor"].rowcount, 0)
            return result

        return wrapper

    with connections["default"].execute_wrapper(watch("default")), connections["data"].execute_wrapper(watch("data")):
        yield found


def _person(make_user, days, email="alice@example.com"):
    user = make_user(email, view_mode="full")
    ensure_subject(user.subject_id)
    synthetic_days(user, days=days)
    return user


def _page(client, path):
    client.get(path)  # the first view of the day starts the daily analyses
    with counted() as found:
        response = client.get(path)
    assert response.status_code == 200
    return found


def _report(found):
    top = Counter(s[:120] for s in found["sql"]).most_common(8)
    listing = "\n".join(s[:150] for s in found["sql"])
    return f"{found['default']} + {found['data']} queries; most repeated: {top}\n{listing}"


BUDGET = {
    "/": 44,  # 41: the chart axes the person set (ADR-0120); 42: the announcements (ADR-0146); 43: unread messages (ADR-0149); 44: a second role (ADR-0154)
    "/values/": 30,
    "/api/v1/analysis": 30,  # the page "Analyses" is the app's; its data cost what the page cost
    "/sources/": 25,
}


@pytest.mark.parametrize("path", list(BUDGET))
def test_a_page_keeps_its_query_budget(make_user, path):
    _person(make_user, 365)
    found = _page(client_for("alice@example.com"), path)
    assert found["default"] + found["data"] <= BUDGET[path], _report(found)


def test_my_values_reads_the_same_rows_after_three_years_as_after_one(make_user):
    """DA-09: /values/ reads a window, not the whole history."""
    _person(make_user, 365)
    _person(make_user, 3 * 365, email="bob@example.com")
    one = _page(client_for("alice@example.com"), "/values/")["observation_rows"]
    three = _page(client_for("bob@example.com"), "/values/")["observation_rows"]
    assert three <= one * 1.1, (one, three)


def test_a_daily_run_without_new_data_writes_no_feature_value(make_user):
    """DA-11: before, four full rebuilds a day; now none without new data, and only differences otherwise."""
    from django.utils import timezone

    from analysis import data
    from analysis.models import AnalysisSchedule
    from conftest import db_role
    from core.rls import subject_context

    user = _person(make_user, 60)
    with db_role("kindly_worker"), subject_context(user.subject_id):
        AnalysisSchedule.objects.get_or_create(subject_id=user.subject_id, defaults={"due_at": timezone.now()})
        assert data.rebuild(user.subject_id)  # the first time: everything
        writes = []

        def watch(execute, sql, params, many, context):
            if "feature_value" in sql and sql.lstrip().upper().startswith(("INSERT", "DELETE", "UPDATE")):
                writes.append(sql[:60])
            return execute(sql, params, many, context)

        with connections["data"].execute_wrapper(watch):
            assert data.rebuild(user.subject_id) is None  # the same data: nothing to do
            AnalysisSchedule.objects.update(features_mark="")
            assert data.rebuild(user.subject_id)  # computed again, but nothing changed: nothing written
        assert writes == []


def test_a_professional_reads_shared_values_with_one_check_per_query(make_user):
    """DA-12 / ZUG-05 c: the share is checked once per query (InitPlan), not once per row (SubPlan)."""
    from core.rls import subject_context
    from sharing.context import viewing
    from sharing.models import Share

    alice = _person(make_user, 30)
    doctor = make_user("doc@example.com")
    ensure_subject(doctor.subject_id)
    with subject_context(alice.subject_id):
        Share.objects.create(
            subject_id=alice.subject_id,
            grantee_id=doctor.subject_id,
            label="Doc",
            role="doctor",
            domains=["vitals", "breathing", "sleep"],
            consent_version="1",
            items=["values"],
        )
    with subject_context(doctor.subject_id), viewing(alice.subject_id):
        with connections["data"].cursor() as cursor:
            cursor.execute(
                "EXPLAIN SELECT concept, day, value FROM observation WHERE subject_id = %s", [str(alice.subject_id)]
            )
            plan = "\n".join(row[0] for row in cursor.fetchall())
        from health.models import Observation

        assert Observation.objects.filter(subject_id=alice.subject_id).exists()
    assert "InitPlan" in plan and "SubPlan" not in plan, plan


def test_the_professional_start_page_keeps_its_budget_however_many_share(make_user):
    """DA-12: per sharing person a fixed number of queries, the values of a window."""
    from core.rls import subject_context
    from sharing.models import Share

    doctor = make_user("doc@example.com", kind="professional")
    doctor.profession, doctor.review = "doctor", "approved"
    doctor.save()
    ensure_subject(doctor.subject_id)
    counts = []
    for n, email in enumerate(["p1@example.com", "p2@example.com", "p3@example.com"]):
        person = _person(make_user, 120, email=email)
        with subject_context(person.subject_id):
            Share.objects.create(
                subject_id=person.subject_id,
                grantee_id=doctor.subject_id,
                label="Doc",
                role="doctor",
                domains=["vitals", "breathing", "sleep"],
                consent_version="1",
                items=["values", "normal", "history"],
            )
        counts.append(sum(_page(client_for("doc@example.com"), "/")[k] for k in ("default", "data")))
    assert counts[2] - counts[1] <= 8 and counts[2] <= 60, counts
