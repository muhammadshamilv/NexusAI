import os

from django.core.management.base import BaseCommand

from accounts.models import Role, RolePermission, User
from accounts.utils import load_permission_catalogue

ROLES = [
    ("Admin", "Runs the system. Cannot read case evidence."),
    ("Lead Investigator", "Runs cases and everything inside them."),
    ("Investigator", "Adds evidence, searches and reviews suggestions."),
    ("Viewer", "Reads cases and searches."),
]


class Command(BaseCommand):
    help = "Create the four standard roles, and the first Admin if FIRST_ADMIN_* is set."

    def handle(self, *args, **options):
        for name, description in ROLES:
            _, created = Role.objects.get_or_create(
                name=name, defaults={"description": description, "is_system": True}
            )
            self.stdout.write(f"{'created' if created else 'exists '}  role {name}")

        catalogue = load_permission_catalogue()
        for role_name, permissions in catalogue["roles"].items():
            role = Role.objects.get(name=role_name)
            unknown = set(permissions) - set(catalogue["permissions"])
            if unknown:
                raise ValueError(f"{role_name} uses permissions not in the catalogue: {unknown}")
            # Only fill a role that has none yet, so changes made later are not undone.
            if not role.permissions.exists():
                RolePermission.objects.bulk_create(
                    RolePermission(role=role, permission=p) for p in permissions
                )
                self.stdout.write(f"filled   {role_name} with {len(permissions)} permissions")

        email = os.environ.get("FIRST_ADMIN_EMAIL", "").strip().lower()
        password = os.environ.get("FIRST_ADMIN_PASSWORD", "")
        if email and password and not User.objects.filter(email=email).exists():
            User.objects.create_user(
                email, password, name="First Admin", role=Role.objects.get(name="Admin")
            )
            self.stdout.write(f"created  first admin {email}")
