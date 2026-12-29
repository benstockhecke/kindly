"""
The intake of medications in the common model (DA-13, ADR-0117): answers and
side effects become raw records and values, which the analysis knows and the
recomputation produces again. Synthetic data only.
"""

from datetime import timedelta

import pytest
from django.utils import timezone

from conftest import db_role
from core.rls import ensure_subject, subject_context

pytestmark = pytest.mark.django_db


@pytest.fixture
def alice(make_user):
    user = make_user("alice@example.com")
    ensure_subject(user.subject_id)
    return user


def _med(user):
    from meds import service

    return service.save(
        user.subject_id,
        None,
        {
            "name": "Synthomed",
            "strength": "5 mg",
            "dose": "1",
            "reason": "",
            "note": "",
            "form": "tablet",
            "times": ["08:00", "20:00"],
            "as_needed": False,
            "remind": False,
        },
    )


def test_answers_become_values_of_the_common_model(alice):
    from health.models import Observation
    from meds import service
    from meds.models import EFFECT, SKIPPED, TAKEN

    today = timezone.localdate()
    with subject_context(alice.subject_id):
        med = _med(alice)
        service.record(med, TAKEN, today, "08:00")
        service.record(med, SKIPPED, today, "20:00")
        service.record(med, TAKEN, today, "20:00")  # changed: the later answer counts
        service.record(med, EFFECT, today, strength=2, description="Synthetic headache")
        taken = sorted(Observation.objects.filter(concept_id="kindly:med.taken").values_list("value", flat=True))
        effect = list(
            Observation.objects.filter(concept_id="kindly:med.effect_strength").values_list("value", flat=True)
        )
        assert taken == [1.0, 1.0] and effect == [2.0]
        assert all(o.detail["medication"] == str(med.uid) for o in Observation.objects.filter(source="kindly"))
        assert not Observation.objects.filter(detail__icontains="Synthomed").exists()  # never the name


def test_the_analysis_knows_the_intake_and_a_recomputation_gives_the_same(alice):
    from analysis import data
    from health.models import Observation
    from health.service import remap_subjects
    from meds import service
    from meds.models import SKIPPED, TAKEN

    today = timezone.localdate()
    with subject_context(alice.subject_id):
        med = _med(alice)
        for n in range(20):
            service.record(med, TAKEN if n % 3 else SKIPPED, today - timedelta(days=n), "08:00")
        before = sorted(Observation.objects.filter(concept_id="kindly:med.taken").values_list("day", "value"))
    with db_role("kindly_owner"):
        remap_subjects(everything=True)
    with subject_context(alice.subject_id):
        assert sorted(Observation.objects.filter(concept_id="kindly:med.taken").values_list("day", "value")) == before
    with db_role("kindly_worker"), subject_context(alice.subject_id):
        data.rebuild(alice.subject_id)
        assert "obs:kindly:med.taken" in data.stored_features(alice.subject_id)


def test_deleting_a_medication_takes_its_intake_records_along(alice):
    from meds import service
    from meds.models import TAKEN
    from sources.models import RawRecord

    with subject_context(alice.subject_id):
        med = _med(alice)
        service.record(med, TAKEN, timezone.localdate(), "08:00")
        assert RawRecord.objects.filter(data_type="med_intake").exists()
        service.delete(med)
        assert not RawRecord.objects.filter(data_type="med_intake").exists()


def test_the_vocabulary_of_suggestions_is_one():
    """DA-27: calendar and plan take the states and origins of a suggestion from one place."""
    from careplan import models as careplan
    from core import suggestions
    from planner import models as planner

    for app in (careplan, planner):
        assert app.SUGGESTED is suggestions.SUGGESTED and app.DECLINED is suggestions.DECLINED
    assert {o for o, _label in planner.ORIGINS} == set(suggestions.ORIGINS)
