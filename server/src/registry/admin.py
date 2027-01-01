from django.contrib import admin

from common.admin_tools import LookOnlyAdmin

from .models import ModelVersion


@admin.register(ModelVersion)
class ModelVersionAdmin(LookOnlyAdmin):
    list_display = ("model", "version", "active", "registered_at")
    list_filter = ("model", "active")
