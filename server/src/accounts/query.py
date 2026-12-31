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
