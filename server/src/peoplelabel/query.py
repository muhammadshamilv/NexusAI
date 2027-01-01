import random

from observations.models import Observation

from .models import PersonLabel


def newest_labels(case_id) -> dict:
    """{observation_id: newest PersonLabel}"""
    out: dict = {}
    for row in PersonLabel.objects.filter(case_id=case_id, observation__isnull=False).order_by("-created_at"):
        out.setdefault(row.observation_id, row)
    return out


class PersonLabelQueryService:
    @staticmethod
    def next_item(case_id) -> dict | None:
        """One person nobody has described yet, picked at random so the sample is not all one video."""
        done = set(newest_labels(case_id))
        people = [
            o for o in Observation.objects.filter(
                case_id=case_id, object_class="person", source__in=["video", "image"],
                evidence__status="ready", evidence__withdrawn_at__isnull=True,
            ) if o.id not in done
        ]
        if not people:
            return None
        return {"observation": random.choice(people), "left": len(people)}

    @staticmethod
    def summary(case_id) -> dict:
        labels = list(newest_labels(case_id).values())
        return {
            "described": len(labels),
            "with_sentence": sum(1 for r in labels if r.sentence.strip()),
            "can_tell": sum(1 for r in labels if r.upper_type != "unknown"),
        }
