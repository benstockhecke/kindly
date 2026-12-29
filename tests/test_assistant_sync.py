"""The assistant asks the data sources of one area for their newest data (request, 2026-12-17: "Synchronisationen
anstoßen, wenn er ein bestimmtes Thema hat"). Synthetic data only."""

from datetime import timedelta

import pytest
from django.utils import timezone

from conftest import db_role
from core.rls import subject_context
from test_assistant import client, fake, sam  # noqa: F401 - fixtures
from test_pro_roles import observe

pytestmark = pytest.mark.django_db(databases=["default", "data"])


def test_the_assistant_asks_the_sources_of_an_area_for_their_newest_data(sam):  # noqa: F811
    from assistant.data import Tools
    from sources import registry
    from sources.models import SourceConnection, SyncState

    sid = sam.subject_id
    observe(sam, "kindly:hydration.intake", {1: 1500.0}, source="garmin")  # synthetic: what Garmin sent
    later = timezone.now() + timedelta(hours=2)
    with subject_context(sid):
        conn = SourceConnection.objects.create(subject_id=sid, source="garmin", status="active")
        with db_role("kindly_worker"):
            waiting = SyncState.objects.create(
                subject_id=sid, connection=conn, data_type="daily", strategy="window", next_run_at=later
            )
            just = SyncState.objects.create(
                subject_id=sid,
                connection=conn,
                data_type="sleep",
                strategy="window",
                next_run_at=later,
                last_attempt_at=timezone.now() - timedelta(minutes=2),
            )
    with db_role("kindly_worker"), subject_context(sid):
        tools = Tools(sid, ["nutrition", "sleep"])
        assert "error" in tools.run("sync_sources", {"area": "vitals"})  # not allowed
        answer = tools.run("sync_sources", {"area": "nutrition"})
        assert answer["started"] == [str(registry.get("garmin").label)]
        waiting.refresh_from_db()
        just.refresh_from_db()
        assert waiting.next_run_at <= timezone.now()  # the worker fetches it now
        assert just.next_run_at == later  # fetched two minutes ago: left alone
        assert tools.run("sync_sources", {"area": "nutrition"}) == {"error": "once per turn"}
        # an area no source delivers: nothing to start
        assert Tools(sid, ["sleep"]).run("sync_sources", {"area": "sleep"})["started"] == []
