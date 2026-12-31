import uuid

from django.db import models


class RunOutcome(models.TextChoices):
    RUNNING = "running", "Running"
    SUCCEEDED = "succeeded", "Succeeded"
    FAILED = "failed", "Failed"


class ProcessingRun(models.Model):
    """One attempt to read one piece of evidence. Every observation can be traced to its run."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    evidence = models.ForeignKey("evidence.Evidence", on_delete=models.PROTECT, related_name="runs")
    model_versions = models.JSONField(default=dict)  # {"statement_reader": "...", "detector": "..."}
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    outcome = models.CharField(max_length=10, choices=RunOutcome.choices, default=RunOutcome.RUNNING)
    observation_count = models.PositiveIntegerField(default=0)
    # What was found but not saved as an observation, and the reason for a failure (for the team, not the person).
    details = models.JSONField(default=dict)

    class Meta:
        db_table = "processing_runs"
        indexes = [models.Index(fields=["evidence", "started_at"], name="runs_evidence_idx")]
