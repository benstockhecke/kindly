"""
Counting use without measuring people (Zielgruppen Z0.2, ADR-0122). Synthetic accounts only.
"""

import pytest
from django.db import connections
from django.test import Client
from django.urls import reverse

from conftest import login

pytestmark = pytest.mark.django_db(databases=["default", "data"])


def test_the_table_holds_no_reference_to_a_person():
    """Only week, metric, key and the sum: no account, no pseudonym, no foreign key."""
    from core.models import UsageCount

    fields = {f.name for f in UsageCount._meta.get_fields()}
    assert fields == {"id", "week", "metric", "key", "count"}
    assert not any(f.is_relation for f in UsageCount._meta.get_fields())
    with connections["data"].cursor() as cursor:
        cursor.execute("SELECT column_name FROM information_schema.columns WHERE table_name = 'usage_count'")
        columns = {row[0] for row in cursor.fetchall()}
    assert columns == {"id", "week", "metric", "key", "count"}


def test_a_function_counts_once_per_week_and_session(make_user):
    from core.models import UsageCount
    from core.usage import week_of

    make_user("use@example.com")
    client = Client()
    login(client, "use@example.com")
    for _ in range(3):
        client.get(reverse("sources:index"))
    row = UsageCount.objects.get(week=week_of(), metric="feature", key="sources")
    assert row.count == 1
    assert not UsageCount.objects.filter(key__icontains="use@").exists()


def test_the_weekly_figures_count_in_the_persons_context(make_user):
    from core.models import UsageCount
    from core.rls import ensure_subject, subject_context
    from core.usage import count_subject, week_of
    from modules import service
    from sources.models import SourceConnection

    user = make_user("weekly@example.com")
    ensure_subject(user.subject_id)
    service.add_package(user, "menopause")
    with subject_context(user.subject_id):
        SourceConnection.objects.create(
            subject_id=user.subject_id, source="garmin", external_account_id="x", status="active"
        )
    week = week_of()
    count_subject(f"usage:{week.isoformat()}:{user.subject_id}", user.subject_id)
    sums = {(r.metric, r.key): r.count for r in UsageCount.objects.filter(week=week)}
    assert sums[("persons", "")] == 1 and sums[("source", "")] == 1 and sums[("topic", "menopause")] == 1
    assert ("sharing", "") not in sums


def test_the_administration_shows_the_sums(make_user, totp_for):
    from core.usage import bump

    admin = make_user("usage-admin@example.com", staff=True)
    admin.is_superuser = True
    admin.save()
    code, _ = totp_for(admin)
    bump("feature", "sleep")
    client = Client()
    login(client, "usage-admin@example.com")
    client.post(reverse("mfa_authenticate"), {"code": code()})
    page = client.get(reverse("administration:usage")).content.decode()
    assert "Nach 4 Wochen" in page or "After 4 weeks" in page
