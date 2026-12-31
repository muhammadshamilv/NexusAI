import uuid

from django.conf import settings
from django.db import models


class ActivityLog(models.Model):
    """Who did what, to which record, when. Written once, never changed."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name="+"
    )
    action = models.CharField(max_length=60)  # like "case.created"
    entity_type = models.CharField(max_length=40)  # like "case"
    entity_id = models.UUIDField(null=True)
    case = models.ForeignKey("cases.Case", null=True, on_delete=models.PROTECT, related_name="+")
    sentence = models.CharField(max_length=300)  # plain words; never personal details
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "activity_log"
        indexes = [models.Index(fields=["case", "created_at"], name="activity_case_idx")]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise RuntimeError("The activity log cannot be changed.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RuntimeError("The activity log cannot be deleted.")
