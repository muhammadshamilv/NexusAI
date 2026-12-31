from .models import OverrideEffect, PermissionOverride, RolePermission


class AccountQueryService:
    @staticmethod
    def permissions_for(user_id) -> set[str]:
        """The role's permissions, plus the person's own overrides. Deny beats grant.

        Read from the database on every request, so a role change works at once.
        """
        allowed = set(
            RolePermission.objects.filter(role__users__id=user_id).values_list(
                "permission", flat=True
            )
        )
        overrides = PermissionOverride.objects.filter(user_id=user_id)
        allowed |= {o.permission for o in overrides if o.effect == OverrideEffect.GRANT}
        allowed -= {o.permission for o in overrides if o.effect == OverrideEffect.DENY}
        return allowed


    @staticmethod
    def list_users() -> list:
        from .models import User

        return list(User.objects.select_related("role").order_by("email"))

    @staticmethod
    def list_roles() -> list[dict]:
        from .models import Role

        rows = []
        for role in Role.objects.order_by("id"):
            permissions = RolePermission.objects.filter(role=role).values_list("permission", flat=True)
            rows.append({"id": str(role.id), "name": role.name, "permissions": sorted(permissions)})
        return rows
