import pytest

from accounts.models import OverrideEffect, PermissionOverride, Role, RolePermission, User
from accounts.query import AccountQueryService
from accounts.utils import load_permission_catalogue

from conftest import make_user


def test_every_default_permission_is_in_the_catalogue():
    catalogue = load_permission_catalogue()
    for role, permissions in catalogue["roles"].items():
        assert set(permissions) <= set(catalogue["permissions"]), role


def test_admin_cannot_read_cases(roles):
    admin = make_user("a@example.com", "Admin")
    allowed = AccountQueryService.permissions_for(admin.id)
    assert "case.view" not in allowed and "users.manage" in allowed


def test_a_deny_beats_a_grant_and_a_role_permission(roles):
    user = make_user("v@example.com", "Viewer")
    PermissionOverride.objects.create(user=user, permission="case.view", effect=OverrideEffect.DENY)
    PermissionOverride.objects.create(user=user, permission="case.create", effect=OverrideEffect.GRANT)
    allowed = AccountQueryService.permissions_for(user.id)
    assert "case.view" not in allowed  # denied, although the Viewer role has it
    assert "case.create" in allowed  # granted on top of the role


def test_a_role_change_works_on_the_next_request(roles):
    user = make_user("v@example.com", "Viewer")
    assert "case.create" not in AccountQueryService.permissions_for(user.id)
    user.role = Role.objects.get(name="Lead Investigator")
    user.save()
    assert "case.create" in AccountQueryService.permissions_for(user.id)


def test_seed_does_not_undo_changes_made_later(roles):
    from django.core.management import call_command

    role = Role.objects.get(name="Viewer")
    RolePermission.objects.filter(role=role, permission="analysis.search").delete()
    call_command("seed", verbosity=0)
    assert not RolePermission.objects.filter(role=role, permission="analysis.search").exists()
