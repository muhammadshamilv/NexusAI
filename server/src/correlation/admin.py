from django.contrib import admin

from common.admin_tools import LookOnlyAdmin

from .models import Link, LinkReview


@admin.register(Link)
class LinkAdmin(LookOnlyAdmin):
    list_display = ("case", "strength", "score", "needs_review", "model_version", "created_at")
    list_filter = ("strength", "needs_review")


@admin.register(LinkReview)
class LinkReviewAdmin(LookOnlyAdmin):
    list_display = ("link", "user", "decision", "created_at")
