import uuid

from django.db import models


class CaseFingerprint(models.Model):
    """What a case looks like, with no names and no evidence: crime category, clothing and vehicle colours, part of
    the day, type of place. The similarity search reads only this table."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    case = models.OneToOneField("cases.Case", on_delete=models.CASCADE, related_name="fingerprint")
    features = models.JSONField(default=dict)
    version = models.CharField(max_length=30)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "case_fingerprints"
