from django.contrib import admin

from common.admin_tools import LookOnlyAdmin
from observations.models import Observation


@admin.register(Observation)
class ObservationAdmin(LookOnlyAdmin):
    list_display = ("object_class", "source", "confidence", "case", "evidence", "starts_at", "is_uncertain")
    list_filter = ("source", "object_class", "is_uncertain")
    ordering = ("-created_at",)
