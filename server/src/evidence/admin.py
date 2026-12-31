from django.contrib import admin

from common.admin_tools import LookOnlyAdmin, NoDeleteAdmin
from evidence.models import Camera, Evidence


@admin.register(Camera)
class CameraAdmin(NoDeleteAdmin):
    list_display = ("name", "place", "case", "clock_correction_seconds")
    search_fields = ("name", "place")


@admin.register(Evidence)
class EvidenceAdmin(LookOnlyAdmin):
    """Evidence can be looked at here, never changed. It is withdrawn on the website, with a reason."""

    list_display = ("title", "kind", "case", "status", "recorded_at", "created_at", "withdrawn_at")
    list_filter = ("kind", "status")
    search_fields = ("title", "original_name")
    ordering = ("-created_at",)
