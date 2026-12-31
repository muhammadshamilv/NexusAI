from celery import shared_task

from .mutation import ProcessingMutationService


@shared_task(name="processing.process_evidence")
def process_evidence(evidence_id: str) -> None:
    """A task gets an id, never a file or an object. The work itself is in mutation.py."""
    ProcessingMutationService.process(evidence_id)
