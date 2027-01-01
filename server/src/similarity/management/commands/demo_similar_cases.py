"""Add (or remove) a few SAMPLE cases so the "Similar cases" box on a case can be tried out.

  python manage.py demo_similar_cases          add six sample cases, led by one sample colleague
  python manage.py demo_similar_cases --remove  take them all away again

The sample cases are made up. They have a title that starts with "SAMPLE", a reference that starts with "DEMO-",
no evidence, and only a fingerprint. The sample colleague cannot sign in (no password)."""
from datetime import datetime

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import Role, User
from cases.models import Case, CaseMember
from similarity.models import CaseFingerprint

COLLEAGUE = "sample.colleague@example.invalid"
# (category, hour, scene, clothing, vehicle type, vehicle colour, part of day, place type)
CASES = [
    ("theft", 22, "Sample jewellery shop", ["upper_colour=blue", "lower_colour=black"], "motorcycle", "white", "night", "shop"),
    ("theft", 23, "Sample phone shop", ["upper_colour=blue", "lower_colour=black", "carried_colour=black"], "motorcycle", "black", "night", "shop"),
    ("burglary", 2, "Sample house", ["upper_colour=black", "lower_colour=black"], "car", "white", "night", "street"),
    ("robbery", 20, "Sample bank road", ["upper_colour=blue", "lower_colour=grey"], "motorcycle", "white", "evening", "street"),
    ("theft", 14, "Sample market", ["upper_colour=red", "carried_colour=black"], None, None, "afternoon", "shop"),
    ("assault", 21, "Sample station", ["upper_colour=grey"], None, None, "night", "station"),
]


class Command(BaseCommand):
    help = "Add or remove sample cases for trying out similar cases."

    def add_arguments(self, parser):
        parser.add_argument("--remove", action="store_true", help="Remove the sample cases and the sample colleague")

    @transaction.atomic
    def handle(self, *args, remove, **options):
        samples = Case.objects.filter(reference__startswith="DEMO-")
        if remove:
            CaseFingerprint.objects.filter(case__in=samples).delete()
            CaseMember.objects.filter(case__in=samples).delete()
            count = samples.count()
            samples.delete()
            User.objects.filter(email=COLLEAGUE).delete()
            self.stdout.write(f"Removed {count} sample cases.")
            return
        if samples.exists():
            self.stdout.write("The sample cases are already there. Use --remove first to make them again.")
            return
        colleague = User.objects.create_user(COLLEAGUE, None, name="Sample colleague", role=Role.objects.get(name="Lead Investigator"))
        day = timezone.localdate()
        for n, (category, hour, scene, clothing, vtype, vcolour, daypart, place) in enumerate(CASES, 1):
            start = timezone.make_aware(datetime(day.year, day.month, day.day, hour))
            case = Case.objects.create(reference=f"DEMO-{n:04d}", title=f"SAMPLE case {chr(64 + n)}", category=category,
                                       scene_name=scene, incident_start=start)
            CaseMember.objects.create(case=case, user=colleague, is_lead=True)
            CaseFingerprint.objects.create(case=case, version="demo", features={
                "clothing": clothing, "actions": [], "category": category, "vehicle_type": vtype,
                "vehicle_colour": vcolour, "part_of_day": daypart, "place_type": place})
        self.stdout.write(f"Added {len(CASES)} sample cases (DEMO-0001 to DEMO-000{len(CASES)}).")
