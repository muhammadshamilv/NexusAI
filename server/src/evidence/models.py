import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class EvidenceKind(models.TextChoices):
    VIDEO = "video", "Video"
    IMAGE = "image", "Image"
    STATEMENT = "statement", "Statement"
    REPORT = "report", "Report"
    NOTE = "note", "Note"
    VEHICLE_INFO = "vehicle_info", "Vehicle information"


class EvidenceStatus(models.TextChoices):
    QUEUED = "queued", "Queued"
    PROCESSING = "processing", "Processing"
    READY = "ready", "Ready"
    FAILED = "failed", "Failed"


class Camera(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    case = models.ForeignKey("cases.Case", on_delete=models.PROTECT, related_name="cameras")
    name = models.CharField(max_length=100)
    place = models.CharField(max_length=200, blank=True)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    # CCTV clocks are often wrong. Real time = recorded at + this + position in the video.
    clock_correction_seconds = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "cameras"
        constraints = [
            models.CheckConstraint(
                condition=Q(latitude__isnull=True) | (Q(latitude__gte=-90) & Q(latitude__lte=90)),
                name="cameras_latitude_in_range",
            ),
            models.CheckConstraint(
                condition=Q(longitude__isnull=True) | (Q(longitude__gte=-180) & Q(longitude__lte=180)),
                name="cameras_longitude_in_range",
            ),
        ]

    def __str__(self) -> str:
        return self.name


class Evidence(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    case = models.ForeignKey("cases.Case", on_delete=models.PROTECT, related_name="evidence_items")
    kind = models.CharField(max_length=15, choices=EvidenceKind.choices)
    title = models.CharField(max_length=150)
    camera = models.ForeignKey(Camera, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    # Where the original file is, relative to EVIDENCE_ROOT. Empty for typed text.
    file_path = models.CharField(max_length=500, blank=True)
    original_name = models.CharField(max_length=255, blank=True)
    sha256 = models.CharField(max_length=64)
    size_bytes = models.BigIntegerField()
    recorded_at = models.DateTimeField(null=True, blank=True)
    text = models.TextField(blank=True)
    witness_label = models.CharField(max_length=60, blank=True)  # "Witness 1", never a real name
    # What a statement says about time and place: {"times": [...], "places": [...]}. Filled when it is read.
    facts = models.JSONField(default=dict, blank=True)
    # For video only. The original is never changed; the browser plays the separate copy.
    duration_seconds = models.FloatField(null=True, blank=True)
    video_width = models.PositiveIntegerField(null=True, blank=True)
    video_height = models.PositiveIntegerField(null=True, blank=True)
    playable_path = models.CharField(max_length=500, blank=True)
    status = models.CharField(max_length=12, choices=EvidenceStatus.choices, default=EvidenceStatus.QUEUED)
    status_message = models.CharField(max_length=300, blank=True)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    # Evidence is withdrawn with a reason, never deleted.
    withdrawn_at = models.DateTimeField(null=True, blank=True)
    withdrawn_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    withdraw_reason = models.CharField(max_length=300, blank=True)

    class Meta:
        db_table = "evidence"
        constraints = [
            # The same file twice in one case is refused by the database itself. A withdrawn item stays on
            # record but no longer counts, so the same file can be added again after a withdrawal.
            models.UniqueConstraint(
                fields=["case", "sha256"], condition=Q(withdrawn_at__isnull=True), name="evidence_case_hash_unique"
            ),
            models.CheckConstraint(
                condition=Q(withdrawn_at__isnull=True) | ~Q(withdraw_reason=""),
                name="evidence_withdrawn_has_reason",
            ),
        ]
        indexes = [models.Index(fields=["case", "created_at"], name="evidence_case_idx")]

    def __str__(self) -> str:
        return self.title
