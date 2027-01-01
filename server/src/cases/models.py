import uuid

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q


class CaseStatus(models.TextChoices):
    OPEN = "open", "Open"
    CLOSED = "closed", "Closed"


# Same names as "crime_categories" in shared/taxonomy.json (version 2).
class CaseCategory(models.TextChoices):
    THEFT = "theft", "Theft"
    BURGLARY = "burglary", "Burglary"
    ROBBERY = "robbery", "Robbery"
    ASSAULT = "assault", "Assault"
    VANDALISM = "vandalism", "Vandalism"
    ABDUCTION = "abduction", "Abduction"
    MURDER = "murder", "Murder"
    SEXUAL_ASSAULT = "sexual_assault", "Sexual assault"
    TERRORISM = "terrorism", "Terrorism"
    OTHER = "other", "Other"


class Case(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # Made by the server, like NX-2026-0001. People never type it.
    reference = models.CharField(max_length=20, unique=True, editable=False)
    title = models.CharField(max_length=150)
    category = models.CharField(max_length=20, choices=CaseCategory.choices)
    scene_name = models.CharField(max_length=200)
    scene_latitude = models.FloatField(
        null=True, blank=True, validators=[MinValueValidator(-90), MaxValueValidator(90)]
    )
    scene_longitude = models.FloatField(
        null=True, blank=True, validators=[MinValueValidator(-180), MaxValueValidator(180)]
    )
    incident_start = models.DateTimeField()
    incident_end = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=10, choices=CaseStatus.choices, default=CaseStatus.OPEN
    )
    # Set when the case is hidden from the main list. Nothing is ever deleted; restoring clears it.
    archived_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "cases"
        constraints = [
            models.CheckConstraint(
                condition=Q(incident_end__isnull=True)
                | Q(incident_end__gte=F("incident_start")),
                name="cases_end_not_before_start",
            ),
            models.CheckConstraint(
                condition=Q(scene_latitude__isnull=True)
                | (Q(scene_latitude__gte=-90) & Q(scene_latitude__lte=90)),
                name="cases_latitude_in_range",
            ),
            models.CheckConstraint(
                condition=Q(scene_longitude__isnull=True)
                | (Q(scene_longitude__gte=-180) & Q(scene_longitude__lte=180)),
                name="cases_longitude_in_range",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.reference} {self.title}"


class CaseMember(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    case = models.ForeignKey(Case, on_delete=models.PROTECT, related_name="members")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="case_memberships"
    )
    is_lead = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "case_members"
        constraints = [
            # A person is a member of a case once, not twice.
            models.UniqueConstraint(fields=["case", "user"], name="case_members_unique"),
        ]
