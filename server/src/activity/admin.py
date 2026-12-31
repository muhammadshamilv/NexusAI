from django.contrib import admin

from activity.models import ActivityLog
from common.admin_tools import LookOnlyAdmin


@admin.register(ActivityLog)
class ActivityLogAdmin(LookOnlyAdmin):
    list_display = ("created_at", "actor", "action", "sentence", "case")
    list_filter = ("action",)
    search_fields = ("sentence",)
    ordering = ("-created_at",)
