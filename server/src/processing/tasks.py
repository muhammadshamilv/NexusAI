from celery import shared_task

from .mutation import ProcessingMutationService


@shared_task(name="processing.process_evidence")
def process_evidence(evidence_id: str) -> None:
    """A task gets an id, never a file or an object. The work itself is in mutation.py."""
    ProcessingMutationService.process(evidence_id)


@shared_task(name="processing.requeue_stuck_evidence")
def requeue_stuck_evidence() -> int:
    from .housekeeping import requeue_stuck_evidence as job

    return job()


@shared_task(name="processing.purge_expired_sessions")
def purge_expired_sessions() -> None:
    from .housekeeping import purge_expired_sessions as job

    job()
