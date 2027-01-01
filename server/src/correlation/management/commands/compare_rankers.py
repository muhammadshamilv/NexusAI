"""Show, for one case, how the trained ranker (M5) orders the links of each statement compared with the hand-set baseline.

Usage:  python manage.py compare_rankers NX-2026-0001
It only reads. It changes nothing. Press "Find links again" in the case first, so the links have an M5 score.
M5's scores only mean something between candidates for the SAME statement, so each statement is compared on its own."""
from collections import defaultdict

from django.core.management.base import BaseCommand, CommandError

from cases.models import Case
from correlation.models import Link

STRENGTH = {"strong": 0, "moderate": 1, "weak": 2}


def line(l) -> str:
    return f"{l.strength:8s} {(l.labels.get('b') or {}).get('summary', '')}"


class Command(BaseCommand):
    help = "Compare the order of each statement's links from the trained ranker and from the hand-set baseline."

    def add_arguments(self, parser):
        parser.add_argument("reference", help="The case reference, like NX-2026-0001")

    def handle(self, *args, reference, **options):
        case = Case.objects.filter(reference=reference).first()
        if case is None:
            raise CommandError(f"No case {reference}")
        links = [l for l in Link.objects.filter(case=case) if "m5_score" in l.values]
        if not links:
            raise CommandError("No link has an M5 score yet. Is the ranker file in ml/weights? Press Find links again, then try again.")
        groups = defaultdict(list)
        for l in links:
            groups[l.observation_a_id].append(l)
        same_first, multi = 0, 0
        blocks = []
        for rows in groups.values():
            base = sorted(rows, key=lambda l: (STRENGTH[l.strength], -l.score))
            trained = sorted(rows, key=lambda l: (STRENGTH[l.strength], -l.values["m5_score"]))
            if len(rows) < 2:
                continue  # one link: nothing to put in order
            multi += 1
            if base[0].id == trained[0].id:
                same_first += 1
            if [l.id for l in base] != [l.id for l in trained]:
                said = (rows[0].labels.get("a") or {}).get("text", "")
                text = f"\nSaid '{said}' ({len(rows)} links)  <- the order differs"
                text += "\n  baseline: " + " | ".join(l.labels.get("b", {}).get("summary", "") for l in base[:3])
                text += "\n  M5:       " + " | ".join(l.labels.get("b", {}).get("summary", "") for l in trained[:3])
                blocks.append(text)
        self.stdout.write(f"{len(links)} links, {len(groups)} statements. Of {multi} statements with 2 or more links, "
                          f"{same_first} have the same best link in both orders.")
        for b in blocks[:8]:
            self.stdout.write(b)
