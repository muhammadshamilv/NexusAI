import uuid

from django.conf import settings
from django.db import models


class Verdict(models.TextChoices):
    RIGHT = "right", "Right"
    WRONG = "wrong", "Wrong"
    UNCLEAR = "unclear", "Can't tell"  # the crop is too small or dark to judge: not counted either way


class ColourCheck(models.Model):
    """A person looked at one colour the computer read and said whether it was right.
    These are how we measure M2 honestly. They are never edited: checking again adds a new row
    and the newest one counts."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    case = models.ForeignKey("cases.Case", on_delete=models.PROTECT, related_name="colour_checks")
    # SET_NULL: reading the evidence again replaces its observations. The check itself is kept,
    # because it still says how the reader did.
    observation = models.ForeignKey(
        "observations.Observation", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    # Which evidence it was about, and what the item looked like (when and where). If the evidence is
    # read again, this is how a check finds its item again instead of being lost.
    evidence = models.ForeignKey("evidence.Evidence", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    fingerprint = models.JSONField(default=dict, blank=True)
    object_class = models.CharField(max_length=20)
    part = models.CharField(max_length=20)          # upper_colour, lower_colour or colour
    read_value = models.CharField(max_length=20)    # what the computer said
    correct_value = models.CharField(max_length=20, blank=True)  # what the person says it really is
    verdict = models.CharField(max_length=10, choices=Verdict.choices)
    model_version = models.CharField(max_length=30, default="m2-rules-1")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "colour_checks"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["case", "observation", "part"], name="colourcheck_lookup_idx")]
