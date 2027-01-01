import uuid

from django.conf import settings
from django.db import models


class Search(models.Model):
    """One search a person ran in a case. Kept so that feedback can be joined to it later.
    The words people typed are stored here and nowhere else (never in the activity log)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    case = models.ForeignKey("cases.Case", on_delete=models.PROTECT, related_name="searches")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    query = models.CharField(max_length=300)
    understood = models.JSONField(default=dict)
    result_count = models.PositiveIntegerField(default=0)
    # What was shown: observation id, strength, score and the reason codes of each result. Kept so that a later
    # decision can be saved together with the comparison values it was made about. No words, only codes.
    results = models.JSONField(default=list)
    model_version = models.CharField(max_length=30)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "searches"
        ordering = ["-created_at"]


class PersonVector(models.Model):
    """Numbers that describe how one person in a video or picture looks (from the picture model, M3).
    Only numbers: no picture and no words are kept here. Deleted with the observation, so reading a
    file again replaces them."""

    observation = models.OneToOneField("observations.Observation", on_delete=models.CASCADE, related_name="vector")
    vector = models.JSONField()
    model_version = models.CharField(max_length=80)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "person_vectors"


class SearchFeedback(models.Model):
    """A person's decision about one search result. Added, never edited: the newest decision by any member is the
    current one and the rest stays as history. Kept with the comparison values and the version that made the result."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    search = models.ForeignKey(Search, on_delete=models.PROTECT, related_name="feedback")
    observation = models.ForeignKey("observations.Observation", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    decision = models.CharField(max_length=15)  # relevant, irrelevant or needs_review
    note = models.CharField(max_length=500, blank=True)
    values = models.JSONField(default=dict)
    model_version = models.CharField(max_length=30)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "search_feedback"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["search", "observation"], name="search_fb_idx")]
