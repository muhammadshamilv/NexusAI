from django.core.files import File
from django.core.management.base import BaseCommand, CommandError

from accounts.models import User
from cases.models import Case
from cases.mutation import CaseMutationService
from evidence.mutation import EvidenceMutationService
from evidence.utils import DuplicateEvidence
from nexus.celery import app
from observations.models import Observation

DEMO_STATEMENT = (
    "The man wore a blue hoodie and black jeans and carried a black backpack. "
    "He was not wearing a helmet. He ran towards a white van parked near the bus stop "
    "at about ten past ten."
)


class Command(BaseCommand):
    help = "Make a demo case with one statement (and optionally one picture), read at once, then list what was found."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True, help="the person who will own the case")
        parser.add_argument("--picture", help="a JPG or PNG to add as evidence")

    def handle(self, *args, email, picture=None, **options):
        user = User.objects.filter(email=email.strip().lower()).first()
        if user is None:
            raise CommandError("No account with that email. Create it with create_user first.")
        app.conf.task_always_eager = True  # read the evidence right now, not through the worker

        case = Case.objects.filter(title="Demo case", members__user=user).first()
        if case is None:
            case = CaseMutationService.create(user.id, {
                "title": "Demo case", "category": "theft", "scene_name": "Main Road, near the bus stop",
                "incident_start": "2026-01-02T22:10:00+05:30",
            })
            self.stdout.write(f"created case {case.reference}")
        else:
            self.stdout.write(f"using case {case.reference}")

        self._add(user, case, {"kind": "statement", "title": "Demo statement", "text": DEMO_STATEMENT,
                               "witness_label": "Witness 1"})
        if picture:
            with open(picture, "rb") as handle:
                upload = File(handle, name=picture.rsplit("/", 1)[-1])
                self._add(user, case, {"kind": "image", "title": "Demo picture", "file": upload})

        self.stdout.write("\nWhat was found:")
        for row in Observation.objects.filter(case=case).order_by("evidence__created_at", "text_start"):
            where = f"chars {row.text_start}-{row.text_end}" if row.text_start is not None else "picture"
            flags = " (negated)" if row.is_negated else ""
            self.stdout.write(f"  {row.source:5s} {row.object_class:11s} {where:16s} conf {row.confidence:.2f}{flags}  {row.attributes}")

    def _add(self, user, case, data):
        try:
            EvidenceMutationService.create(user.id, case, data)
            self.stdout.write(f"added {data['kind']}")
        except DuplicateEvidence:
            self.stdout.write(f"{data['kind']} already in the case")
