from django import forms
from django.contrib import admin
from django.contrib.auth.models import Group

from accounts.models import LoginAttempt, PermissionOverride, Role, RolePermission, User
from accounts.schemas import MIN_PASSWORD
from common.admin_tools import LookOnlyAdmin, LookOnlyInline, NoDeleteAdmin


# Django's own "Groups" are not used here (roles do that job), so the page is hidden.
admin.site.unregister(Group)


class UserForm(forms.ModelForm):
    new_password = forms.CharField(
        label="Password",
        required=False,
        min_length=MIN_PASSWORD,
        widget=forms.PasswordInput(render_value=False, attrs={"autocomplete": "new-password"}),
        help_text=f"At least {MIN_PASSWORD} characters. It is saved only as a scrambled hash. "
        "Leave it empty to keep the current password.",
    )

    class Meta:
        model = User
        fields = ["email", "name", "role", "status", "is_staff"]

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()  # the database refuses capital letters

    def clean(self):
        data = super().clean()
        if self.instance._state.adding and not data.get("new_password"):
            self.add_error("new_password", "A new person needs a password.")
        return data

    def save(self, commit=True):
        user = super().save(commit=False)
        if self.cleaned_data.get("new_password"):
            user.set_password(self.cleaned_data["new_password"])  # hashes it with argon2
        if commit:
            user.save()
        return user


@admin.register(User)
class UserAdmin(NoDeleteAdmin):  # a person is disabled (status), never deleted
    form = UserForm
    list_display = ("email", "name", "role", "status", "is_staff", "created_at")
    list_filter = ("role", "status", "is_staff")
    search_fields = ("email", "name")
    ordering = ("email",)
    fields = ("email", "name", "role", "status", "is_staff", "new_password", "created_at", "failed_login_count", "locked_until")
    readonly_fields = ("created_at", "failed_login_count", "locked_until")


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
