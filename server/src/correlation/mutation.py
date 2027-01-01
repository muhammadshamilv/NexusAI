from django.db import transaction
from rest_framework.exceptions import NotFound

from activity.mutation import ActivityMutationService
from cases.models import Case
from cases.utils import CASE_ENTITY, assert_case_open

from similarity.service import SimilarityService

from .models import LinkReview
from .query import LinkQueryService
from .service import CorrelationService


class CorrelationMutationService:
    @staticmethod
    def review(actor_id, case_id, link_id, decision: str, note: str):
        with transaction.atomic():
            case = Case.objects.select_for_update().get(id=case_id)
            assert_case_open(case)  # a closed or archived case is read-only
            link = LinkQueryService.get_in_case(case_id, link_id)
            if link is None:
                raise NotFound("Link not found.")
            LinkReview.objects.create(
                link=link, user_id=actor_id, decision=decision, note=note.strip(),
                values=link.values, model_version=link.model_version,
            )
            if link.needs_review:
                link.needs_review = False  # a person has looked again
                link.save(update_fields=["needs_review", "updated_at"])
            SimilarityService.rebuild(case_id)  # a decision can change what the fingerprint is built from
            # The log says that a decision was made, never what the statement or video contained.
            ActivityMutationService.record(
                actor_id, "link.reviewed", CASE_ENTITY, case.id,
                f"Reviewed a suggested link in case {case.reference}", case_id=case.id,
            )
        return LinkQueryService.get_in_case(case_id, link_id)

    @staticmethod
    def refresh(actor_id, case_id) -> int:
        with transaction.atomic():
            case = Case.objects.select_for_update().get(id=case_id)
            assert_case_open(case)
            count = CorrelationService.refresh(case_id)
            ActivityMutationService.record(
                actor_id, "links.refreshed", CASE_ENTITY, case.id,
                f"Looked for links in case {case.reference}", case_id=case.id,
            )
        return count
