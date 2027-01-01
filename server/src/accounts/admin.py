from django import forms
from django.contrib import admin
from django.contrib.auth.models import Group

from accounts.models import LoginAttempt, PermissionOverride, Role, RolePermission, User
from common.admin_tools import LookOnlyAdmin, LookOnlyInline, NoDeleteAdmin


# Django's own "Groups" are not used here (roles do that job), so the page is hidden.
admin.site.unregister(Group)


class UserForm(forms.ModelForm):
    """The admin page cannot set or change a password. People choose their own (see accounts/mutation.py)."""

    class Meta:
        model = User
        fields = ["email", "name", "organisation", "requested_role", "role", "status", "is_staff"]


@admin.register(User)
class UserAdmin(NoDeleteAdmin):  # a person is disabled (status), never deleted
    form = UserForm
    list_display = ("email", "name", "role", "status", "is_staff", "created_at")
    list_filter = ("role", "status", "is_staff")
    search_fields = ("email", "name")
    ordering = ("email",)
    fields = ("email", "name", "organisation", "requested_role", "role", "status", "is_staff", "created_at", "failed_login_count", "locked_until")
    readonly_fields = ("created_at", "failed_login_count", "locked_until")

    def has_add_permission(self, request):
        return False  # people ask for access on the sign-in page, and an admin approves them


class RolePermissionInline(LookOnlyInline):
    model = RolePermission


@admin.register(Role)
class RoleAdmin(LookOnlyAdmin):
    list_display = ("name", "description", "is_system")
    inlines = [RolePermissionInline]


@admin.register(PermissionOverride)
class PermissionOverrideAdmin(LookOnlyAdmin):
    list_display = ("user", "permission", "effect")


@admin.register(LoginAttempt)
class LoginAttemptAdmin(LookOnlyAdmin):
    list_display = ("created_at", "email", "outcome", "ip_address")
    list_filter = ("outcome",)
    ordering = ("-created_at",)
