"""Small helpers shared by the admin pages."""
from django.contrib import admin


class LookOnlyAdmin(admin.ModelAdmin):
    """A page that shows records but cannot add, change or delete them (evidence, results, logs)."""

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class LookOnlyInline(admin.TabularInline):
    extra = 0

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class NoDeleteAdmin(admin.ModelAdmin):
    """A page where records can be added and edited but never deleted."""

    def has_delete_permission(self, request, obj=None):
        return False
