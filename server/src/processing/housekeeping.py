"""Small jobs that keep the system tidy. Each one gets "now" as an argument, so tests need no clock."""

from datetime import datetime, timedelta

from django.core.management import call_command
from django.db import transaction
from django.utils import timezone

from activity.mutation import ActivityMutationService
from evidence.models import Evidence, EvidenceStatus

from .models import ProcessingRun, RunOutcome
from .mutation import queue_processing

STUCK_AFTER = timedelta(hours=2)


def requeue_stuck_evidence(now: datetime | None = None) -> int:
    """Evidence that has been "processing" for over 2 hours was probably lost when a worker or
    the laptop stopped. Put it back in the queue. Reading is safe to repeat: a second run
    replaces the first, so nothing is ever doubled. Returns how many were queued again."""
    now = now or timezone.now()
    limit = now - STUCK_AFTER
    stuck = Evidence.objects.filter(
        withdrawn_at__isnull=True, status=EvidenceStatus.PROCESSING,
        runs__outcome=RunOutcome.RUNNING, runs__started_at__lt=limit,
    ).distinct()
    count = 0
    for item_id in list(stuck.values_list("id", flat=True)):
        with transaction.atomic():
            item = Evidence.objects.select_for_update().get(id=item_id)
            if item.status != EvidenceStatus.PROCESSING:
                continue  # it finished while we were looking
            ProcessingRun.objects.filter(evidence=item, outcome=RunOutcome.RUNNING).update(
                outcome=RunOutcome.FAILED, finished_at=now, details={"error": "Stopped: no result after 2 hours."}
            )
            item.status = EvidenceStatus.QUEUED
            item.status_message = ""
            item.save(update_fields=["status", "status_message"])
            ActivityMutationService.record(
                None, "evidence.requeued", "evidence", item.id,
                "Queued evidence again because it had been processing for over 2 hours", case_id=item.case_id,
            )
            queue_processing(item.id)
        count += 1
    return count


def purge_expired_sessions() -> None:
    """Delete sign-in sessions that have run out. (Django already knows how.)"""
    call_command("clearsessions")


JOBS = {
    "requeue_stuck_evidence": requeue_stuck_evidence,
    "purge_expired_sessions": purge_expired_sessions,
}
