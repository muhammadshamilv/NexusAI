from common.admin_tools import LookOnlyAdmin
from django.contrib import admin

from .models import Search, SearchFeedback


@admin.register(Search)
class SearchAdmin(LookOnlyAdmin):
    list_display = ("case", "result_count", "model_version", "created_at")  # the typed words are not listed


@admin.register(SearchFeedback)
class SearchFeedbackAdmin(LookOnlyAdmin):
    list_display = ("decision", "model_version", "created_at")
