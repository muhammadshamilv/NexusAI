from django.core.management.base import BaseCommand, CommandError

from processing.housekeeping import JOBS


class Command(BaseCommand):
    help = "Run one scheduled job by hand: run_job requeue_stuck_evidence"

    def add_arguments(self, parser):
        parser.add_argument("name", choices=sorted(JOBS))

    def handle(self, *args, name, **options):
        if name not in JOBS:
            raise CommandError(f"No job called {name}.")
        result = JOBS[name]()
        self.stdout.write(f"{name}: done" + (f" ({result} queued again)" if isinstance(result, int) else ""))
