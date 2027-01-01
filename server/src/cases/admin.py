from django.contrib import admin

from cases.models import Case, CaseMember
from common.admin_tools import NoDeleteAdmin


@admin.register(Case)
class CaseAdmin(NoDeleteAdmin):
    list_display = ("reference", "title", "category", "scene_name", "incident_start", "status", "archived_at")
    list_filter = ("status", "category")
    search_fields = ("reference", "title", "scene_name")
    ordering = ("-created_at",)
    readonly_fields = ("reference", "created_at", "updated_at")

    def has_add_permission(self, request):
        return False  # new cases are made on the website, which gives each one its reference


@admin.register(CaseMember)
class CaseMemberAdmin(admin.ModelAdmin):
    list_display = ("case", "user", "is_lead", "created_at")
