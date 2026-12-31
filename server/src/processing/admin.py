from django.contrib import admin

from common.admin_tools import LookOnlyAdmin
from processing.models import ProcessingRun


@admin.register(ProcessingRun)
class ProcessingRunAdmin(LookOnlyAdmin):
    list_display = ("evidence", "outcome", "observation_count", "started_at", "finished_at")
    list_filter = ("outcome",)
    ordering = ("-started_at",)
