import uuid

from django.conf import settings
from django.db import models


class PersonLabel(models.Model):
    """A person looked at one person in a video or picture and described what they wear and carry.
    These are the right answers used to measure the clothing reader and the search by sentence (M3).
    They are never edited: describing again adds a new row and the newest one counts."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    case = models.ForeignKey("cases.Case", on_delete=models.PROTECT, related_name="person_labels")
    observation = models.ForeignKey(
        "observations.Observation", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    evidence = models.ForeignKey("evidence.Evidence", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    fingerprint = models.JSONField(default=dict, blank=True)
    # Values come from shared/taxonomy.json: upper_types, lower_types, carried, headwear.
    # "unknown" means the person could not tell from the picture.
    upper_type = models.CharField(max_length=20)
    lower_type = models.CharField(max_length=20)
    carried = models.CharField(max_length=20)
    headwear = models.CharField(max_length=20)
    sentence = models.CharField(max_length=300, blank=True)  # the person's own words, like a witness would say it
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "person_labels"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["case", "observation"], name="personlabel_lookup_idx")]
