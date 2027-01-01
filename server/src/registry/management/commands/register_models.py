from django.core.management.base import BaseCommand

from registry.mutation import RegistryMutationService


class Command(BaseCommand):
    help = "Register the model files on this computer as the active versions (same as the button on the Model versions page)."

    def add_arguments(self, parser):
        parser.add_argument("--confirm", action="store_true", help="Also accept a new picture-search version (all evidence must be processed again).")

    def handle(self, *args, **options):
        changes = RegistryMutationService.register_current(None, options["confirm"])
        if not changes:
            self.stdout.write("Nothing changed. Every model file is the registered one.")
        for c in changes:
            self.stdout.write(f"{c['model']}: {c['from'] or 'not registered'} -> {c['to']}")
