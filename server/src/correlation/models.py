import uuid

from django.conf import settings
from django.db import models


class LinkStrength(models.TextChoices):
    STRONG = "strong", "Strong"
    MODERATE = "moderate", "Moderate"
    WEAK = "weak", "Weak"


class Decision(models.TextChoices):
    RELEVANT = "relevant", "Relevant"
    IRRELEVANT = "irrelevant", "Irrelevant"
    NEEDS_REVIEW = "needs_review", "Needs review"


class Link(models.Model):
    """A suggestion that a statement and a camera or picture support each other. Never a fact:
    a person accepts or rejects it. Side A is always the statement, side B the camera or picture."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    case = models.ForeignKey("cases.Case", on_delete=models.PROTECT, related_name="links")
    # SET_NULL: if evidence is read again its observations are replaced. A link a person already
    # decided on is kept (and marked "needs review") instead of silently disappearing.
    observation_a = models.ForeignKey(
        "observations.Observation", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    observation_b = models.ForeignKey(
        "observations.Observation", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    evidence_a = models.ForeignKey("evidence.Evidence", on_delete=models.PROTECT, related_name="+")
    evidence_b = models.ForeignKey("evidence.Evidence", on_delete=models.PROTECT, related_name="+")
    score = models.FloatField()
    strength = models.CharField(max_length=10, choices=LinkStrength.choices)
    values = models.JSONField(default=dict)   # the comparison values the score was made from
    reasons = models.JSONField(default=list)  # plain sentences, each with a weight and a pointer
    labels = models.JSONField(default=dict)   # what each side looked like when the link was made
    model_version = models.CharField(max_length=30)
    needs_review = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "links"
        constraints = [
            models.UniqueConstraint(fields=["observation_a", "observation_b"], name="links_pair_unique"),
        ]
        indexes = [models.Index(fields=["case"], name="links_case_idx")]


class LinkReview(models.Model):
    """A decision about a link. Added, never edited: the newest one is current and the rest is history."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    link = models.ForeignKey(Link, on_delete=models.PROTECT, related_name="reviews")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    decision = models.CharField(max_length=15, choices=Decision.choices)
    note = models.CharField(max_length=500, blank=True)
    # The comparison values and model version at the time, so a decision can be used to train later.
    values = models.JSONField(default=dict)
    model_version = models.CharField(max_length=30)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "link_reviews"
        ordering = ["-created_at"]
