from django.db import models
from django.db.models import Q


class ModelVersion(models.Model):
    """One version of one AI model: the file it came from (by hash), how well it did, and whether it is the one in use.
    Every processing run copies the active versions, so every observation can be traced back to them."""

    model = models.CharField(max_length=30)  # detector, colours, people_search, statement_reader, ranker, similarity
    version = models.CharField(max_length=120)
    file = models.CharField(max_length=200, blank=True)  # the file's name only; empty for a model with no file
    file_hash = models.CharField(max_length=64, blank=True)  # SHA-256 of the file (or of every file in a folder)
    scores = models.JSONField(default=list)  # [{"label": "...", "value": "..."}]
    card = models.TextField(blank=True)  # the model card in plain words
    active = models.BooleanField(default=False)
    registered_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "model_versions"
        constraints = [
            models.UniqueConstraint(fields=["model", "version"], name="model_version_once"),
            # The database itself refuses a second active version of the same model.
            models.UniqueConstraint(fields=["model"], condition=Q(active=True), name="one_active_version_per_model"),
        ]
