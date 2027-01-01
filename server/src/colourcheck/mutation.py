import logging

from django.db import transaction
from rest_framework.exceptions import NotFound, ValidationError

from activity.mutation import ActivityMutationService
from cases.models import Case
from cases.utils import CASE_ENTITY, assert_case_open
from correlation.service import CorrelationService
from observations.models import Observation
from observations.utils import load_taxonomy

from .fingerprint import fingerprint, same_place
from .models import ColourCheck, Verdict

logger = logging.getLogger(__name__)


class ColourCheckMutationService:
    @staticmethod
    def record(actor_id, case_id, observation_id, part: str, verdict: str, correct_value: str) -> ColourCheck:
        colours = set(load_taxonomy()["colours"]) - {"unknown"}
        if verdict == Verdict.WRONG and correct_value not in colours:
            raise ValidationError({"correct_value": ["Choose what the colour really is."]})
        with transaction.atomic():
            case = Case.objects.select_for_update().get(id=case_id)
            assert_case_open(case)
            obs = Observation.objects.filter(id=observation_id, case_id=case_id).first()
            if obs is None:
                raise NotFound("Not found.")
            value = (obs.attributes.get(part) or {}).get("value")
            if not value:
                raise ValidationError({"part": ["This item has no such colour."]})
            check = ColourCheck.objects.create(
                case=case, observation=obs, evidence_id=obs.evidence_id, fingerprint=fingerprint(obs.box),
                object_class=obs.object_class, part=part, read_value=value,
                correct_value=correct_value if verdict == Verdict.WRONG else (value if verdict == Verdict.RIGHT else ""),
                verdict=verdict, user_id=actor_id,
            )
            ActivityMutationService.record(
                actor_id, "colour.checked", CASE_ENTITY, case.id,
                f"Checked a colour reading in case {case.reference}", case_id=case.id,
            )
        # A checked colour changes which links make sense, so look for links again now. If that fails,
        # the check itself is still kept.
        try:
            with transaction.atomic():
                CorrelationService.refresh(case_id)
        except Exception:
            logger.exception("Could not refresh links after a colour check")
        return check

    @staticmethod
    def reattach(evidence_id) -> int:
        """After evidence is read again: give each orphaned check back to the new item that is at the
        same time and place. Call this before looking for links. Returns how many were given back."""
        orphans = list(ColourCheck.objects.filter(evidence_id=evidence_id, observation__isnull=True).exclude(fingerprint={}))
        if not orphans:
            return 0
        fresh = list(Observation.objects.filter(evidence_id=evidence_id, source__in=["video", "image"]))
        taken = {(c.observation_id, c.part) for c in ColourCheck.objects.filter(evidence_id=evidence_id, observation__isnull=False)}
        given = 0
        # newest check first, so when someone checked the same item twice the newest answer is kept
        for check in sorted(orphans, key=lambda c: c.created_at, reverse=True):
            best, best_score = None, 0.0
            for o in fresh:
                if o.object_class != check.object_class or (o.id, check.part) in taken or check.part not in o.attributes:
                    continue
                score = same_place(check.fingerprint, fingerprint(o.box))
                if score > best_score:
                    best, best_score = o, score
            if best is not None:
                check.observation = best
                check.save(update_fields=["observation"])
                taken.add((best.id, check.part))
                given += 1
        return given
