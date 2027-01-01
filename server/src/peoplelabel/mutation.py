from django.db import transaction
from rest_framework.exceptions import NotFound, ValidationError

from activity.mutation import ActivityMutationService
from cases.models import Case
from cases.utils import CASE_ENTITY, assert_case_open
from colourcheck.fingerprint import fingerprint
from observations.models import Observation
from observations.utils import load_taxonomy

from .models import PersonLabel


class PersonLabelMutationService:
    @staticmethod
    def record(actor_id, case_id, observation_id, upper_type, lower_type, carried, headwear, sentence) -> PersonLabel:
        t = load_taxonomy()
        allowed = {
            "upper_type": (upper_type, t["upper_types"]), "lower_type": (lower_type, t["lower_types"]),
            "carried": (carried, t["carried"]), "headwear": (headwear, t["headwear"]),
        }
        problems = {name: ["Choose one of the listed answers."] for name, (value, ok) in allowed.items() if value not in ok}
        if problems:
            raise ValidationError(problems)
        with transaction.atomic():
            case = Case.objects.select_for_update().get(id=case_id)
            assert_case_open(case)
            obs = Observation.objects.filter(id=observation_id, case_id=case_id, object_class="person").first()
            if obs is None:
                raise NotFound("Not found.")
            label = PersonLabel.objects.create(
                case=case, observation=obs, evidence_id=obs.evidence_id, fingerprint=fingerprint(obs.box),
                upper_type=upper_type, lower_type=lower_type, carried=carried, headwear=headwear,
                sentence=sentence.strip(), user_id=actor_id,
            )
            # The activity log never holds the sentence or any clothing, only that a description was added.
            ActivityMutationService.record(
                actor_id, "person.described", CASE_ENTITY, case.id,
                f"Described a person in case {case.reference}", case_id=case.id,
            )
        return label
