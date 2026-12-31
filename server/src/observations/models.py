import uuid

from django.db import models
from django.db.models import F, Q


class ObservationSource(models.TextChoices):
    VIDEO = "video", "Video"
    IMAGE = "image", "Image"
    TEXT = "text", "Text"


class Observation(models.Model):
    """One described or detected item. Everything the app compares starts here."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    case = models.ForeignKey("cases.Case", on_delete=models.PROTECT, related_name="observations")
    evidence = models.ForeignKey("evidence.Evidence", on_delete=models.PROTECT, related_name="observations")
    run = models.ForeignKey("processing.ProcessingRun", on_delete=models.PROTECT, related_name="observations")
    source = models.CharField(max_length=5, choices=ObservationSource.choices)
    object_class = models.CharField(max_length=20)  # a value from shared/taxonomy.json
    # {"upper_colour": {"value": "blue", "confidence": 0.88}}
    attributes = models.JSONField(default=dict)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    time_is_approximate = models.BooleanField(default=False)
    camera = models.ForeignKey("evidence.Camera", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    confidence = models.FloatField()
    # For a picture: {"x1","y1","x2","y2","width","height"} in pixels. (Video boxes over time come later.)
    box = models.JSONField(null=True, blank=True)
    text_start = models.PositiveIntegerField(null=True, blank=True)  # character positions, for text
    text_end = models.PositiveIntegerField(null=True, blank=True)
    is_negated = models.BooleanField(default=False)
    is_uncertain = models.BooleanField(default=False)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="children")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "observations"
        constraints = [
            models.CheckConstraint(
                condition=Q(starts_at__isnull=True) | Q(ends_at__isnull=True) | Q(ends_at__gte=F("starts_at")),
                name="observations_end_not_before_start",
            ),
            models.CheckConstraint(
                condition=Q(confidence__gte=0) & Q(confidence__lte=1),
                name="observations_confidence_0_to_1",
            ),
            models.CheckConstraint(
                condition=Q(text_start__isnull=True) | Q(text_end__gt=F("text_start")),
                name="observations_text_range_valid",
            ),
        ]
        indexes = [
            models.Index(fields=["case", "object_class"], name="obs_case_class_idx"),
            models.Index(fields=["evidence"], name="obs_evidence_idx"),
        ]
