from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from activity.models import ActivityLog
from evidence.models import Evidence
from processing import inference
from processing.housekeeping import JOBS, requeue_stuck_evidence
from processing.models import ProcessingRun, RunOutcome

from conftest import CASE_BODY


@pytest.fixture
def stuck_item(lead, monkeypatch):
    """A statement that was being read when the worker died: status processing, a run still 'running'."""
    monkeypatch.setattr(inference, "read_statement", lambda text: [])
    case_id = lead.post("/api/cases", CASE_BODY, format="json").json()["id"]
    body = {"kind": "statement", "title": "S", "text": "A man walked past.", "witness_label": "Witness 1"}
    item = Evidence.objects.get(id=lead.post(f"/api/cases/{case_id}/evidence", body, format="json").json()["id"])
    Evidence.objects.filter(id=item.id).update(status="processing")
    ProcessingRun.objects.filter(evidence=item).delete()
    return item


def start_run(item, hours_ago):
    run = ProcessingRun.objects.create(evidence=item)
    ProcessingRun.objects.filter(id=run.id).update(started_at=timezone.now() - timedelta(hours=hours_ago))
    return run


def test_evidence_stuck_for_over_two_hours_is_queued_again_and_then_read(stuck_item, django_capture_on_commit_callbacks):
    old = start_run(stuck_item, hours_ago=3)
    with django_capture_on_commit_callbacks(execute=True):
        assert requeue_stuck_evidence() == 1
    stuck_item.refresh_from_db()
    assert stuck_item.status == "ready"  # the worker read it again
    old.refresh_from_db()
    assert old.outcome == RunOutcome.FAILED
    assert ActivityLog.objects.filter(action="evidence.requeued", entity_id=stuck_item.id).exists()


def test_evidence_that_started_recently_is_left_alone(stuck_item):
    start_run(stuck_item, hours_ago=1)
    assert requeue_stuck_evidence() == 0
    stuck_item.refresh_from_db()
    assert stuck_item.status == "processing"


def test_withdrawn_evidence_is_never_queued_again(stuck_item):
    start_run(stuck_item, hours_ago=5)
    Evidence.objects.filter(id=stuck_item.id).update(withdrawn_at=timezone.now(), withdraw_reason="x")
    assert requeue_stuck_evidence() == 0


def test_the_job_can_be_run_by_hand_and_both_are_scheduled(stuck_item, capsys):
    from nexus.celery import app

    call_command("run_job", "purge_expired_sessions")
    call_command("run_job", "requeue_stuck_evidence")
    assert "requeue_stuck_evidence: done (0 queued again)" in capsys.readouterr().out
    assert set(app.conf.beat_schedule) == set(JOBS)
