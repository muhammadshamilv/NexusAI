from getpass import getpass

from django.core.management.base import BaseCommand, CommandError

from accounts.models import Role, User


class Command(BaseCommand):
    help = "Create one account. The password is typed here, hidden, and never shown or saved in plain text."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True)
        parser.add_argument("--name", required=True)
        parser.add_argument("--role", required=True)

    def handle(self, *args, email, name, role, **options):
        try:
            role_row = Role.objects.get(name=role)
        except Role.DoesNotExist:
            names = ", ".join(Role.objects.values_list("name", flat=True))
            raise CommandError(f"No role called '{role}'. Roles: {names}. Run seed first.")
        email = email.strip().lower()
        if User.objects.filter(email=email).exists():
            raise CommandError("That email already has an account.")
        password = getpass("Password (at least 10 characters): ")
        if len(password) < 10:
            raise CommandError("The password is too short.")
        if getpass("Type it again: ") != password:
            raise CommandError("The two passwords are different.")
        User.objects.create_user(email, password, name=name, role=role_row)
        self.stdout.write(f"created  {email} as {role}")
