"""
The training plan of a professional (Zielgruppen Z5, ADR-0127): "How was it?" after each session, the
professional sees done days, effort and mood, changes the plan; kindly suggests no change. Synthetic data only.
"""

import pytest
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from conftest import app_page, login

pytestmark = pytest.mark.django_db(databases=["default", "data"])

PLAN = {
    "action": "add",
    "kind": "training",
    "title": "Rücken zweimal pro Woche",
    "ex_name": ["Kniebeuge"],
    "ex_sets": ["3"],
    "ex_reps": ["10"],
    "ex_weight": [""],
    "time": "17:00",
}


def _pair(make_user):
    from conftest import db_role
    from core.rls import ensure_subject, subject_context
    from sharing.models import Share

    person = make_user("athlete@example.com")
    coach = make_user("coach@example.com", kind="professional")
    coach.profession, coach.first_name, coach.review = "trainer", "Coach", "approved"
    coach.save()
    ensure_subject(person.subject_id)
    with db_role("kindly_owner"), subject_context(person.subject_id):
        share = Share.objects.create(
            subject_id=person.subject_id,
            grantee_id=coach.subject_id,
            grantee_hmac="0" * 64,
            label="Synthetic",
            role="doctor",
            domains=["training"],
            items=["values", "suggest_plan"],
            consent_version="share-consent/1",
        )
    a, c = Client(), Client()
    login(a, "athlete@example.com")
    login(c, "coach@example.com")
    return person, coach, share, a, c


def test_how_was_it_after_a_session_and_the_professional_sees_it(make_user):
    from careplan.models import Task
    from core.rls import subject_context

    person, coach, share, a, c = _pair(make_user)
    c.post(reverse("care:suggest_task", args=[share.pk]), PLAN)
    with subject_context(person.subject_id):
        task = Task.objects.get(subject_id=person.subject_id)
    a.post(reverse("careplan:index"), {"uid": task.uid, "action": "accept"})
    a.post(reverse("careplan:index"), {"uid": task.uid, "action": "tick"})
    page = app_page(a, "careplan:index", "/api/v1/careplan")
    today = timezone.localdate().isoformat()
    assert f'"ask": "{today}"' in page  # "How was it?" for the session of today
    a.post(reverse("careplan:index"), {"uid": task.uid, "action": "feedback", "day": today, "effort": "6", "mood": "3"})
    with subject_context(person.subject_id):
        task.refresh_from_db()
    assert task.feedback == {today: {"effort": 6, "mood": 3}}
    assert '"ask": null' in app_page(a, "careplan:index", "/api/v1/careplan")
    pro = c.get(reverse("care:person", args=[share.pk]) + "?tab=plan").content.decode()
    assert "Rücken zweimal" in pro, pro[pro.find("<main") : pro.find("<main") + 3000]
    assert "Stimmung danach" in pro and "etwas besser" in pro and ">6<" in pro


def test_the_professional_changes_the_plan_the_person_decides(make_user):
    from careplan.models import ACTIVE, ENDED, Task
    from core.rls import subject_context

    person, coach, share, a, c = _pair(make_user)
    c.post(reverse("care:suggest_task", args=[share.pk]), PLAN)
    with subject_context(person.subject_id):
        first = Task.objects.get(subject_id=person.subject_id)
    a.post(reverse("careplan:index"), {"uid": first.uid, "action": "accept"})
    page = c.get(reverse("care:person", args=[share.pk]) + "?tab=plan").content.decode()
    assert 'name="replaces"' in page
    c.post(
        reverse("care:suggest_task", args=[share.pk]), {**PLAN, "title": "Rücken dreimal", "replaces": str(first.uid)}
    )
    with subject_context(person.subject_id):
        second = Task.objects.exclude(pk=first.pk).get(subject_id=person.subject_id)
        assert Task.objects.get(pk=first.pk).status == ACTIVE  # nothing changes before the person decides
    a.post(reverse("careplan:index"), {"uid": second.uid, "action": "accept"})
    with subject_context(person.subject_id):
        assert Task.objects.get(pk=first.pk).status == ENDED and Task.objects.get(pk=second.pk).status == ACTIVE
