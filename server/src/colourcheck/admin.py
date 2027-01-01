from common.admin_tools import LookOnlyAdmin
from django.contrib import admin

from .models import ColourCheck


@admin.register(ColourCheck)
class ColourCheckAdmin(LookOnlyAdmin):
    list_display = ("case", "object_class", "part", "read_value", "correct_value", "verdict", "created_at")
    list_filter = ("verdict", "part")
