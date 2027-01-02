from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.utils import require_permission
from cases.query import CaseQueryService

from .mutation import CorrelationMutationService
from .query import LinkQueryService
from .scenes import build_scenes
from .schemas import ReviewInput
from .utils import current_review, to_link


class LinkListRoute(APIView):
    @require_permission("case.view")
    def get(self, request: Request, case_id) -> Response:
        case = CaseQueryService.get_for_member(case_id, request.user.id)
        return Response([to_link(l) for l in LinkQueryService.list_for_case(case.id)])


class SceneListRoute(APIView):
    """Links that agree on the same moment, joined into scenes. A rejected link is left out."""

    @require_permission("case.view")
    def get(self, request: Request, case_id) -> Response:
        case = CaseQueryService.get_for_member(case_id, request.user.id)
        rows = LinkQueryService.list_for_case(case.id)
        links = [l for l in rows if not (current_review(l) and current_review(l).decision == "irrelevant")]
        accepted = {l.id for l in links if current_review(l) and current_review(l).decision == "relevant"}
        return Response(build_scenes(links, accepted))


class LinkRefreshRoute(APIView):
    @require_permission("analysis.review")
    def post(self, request: Request, case_id) -> Response:
        case = CaseQueryService.get_for_member(case_id, request.user.id)
        CorrelationMutationService.refresh(request.user.id, case.id)
        return Response([to_link(l) for l in LinkQueryService.list_for_case(case.id)])


class LinkReviewRoute(APIView):
    @require_permission("analysis.review")
    def post(self, request: Request, case_id, link_id) -> Response:
        case = CaseQueryService.get_for_member(case_id, request.user.id)
        data = ReviewInput(data=request.data)
        data.is_valid(raise_exception=True)
        link = CorrelationMutationService.review(
            request.user.id, case.id, link_id, data.validated_data["decision"], data.validated_data["note"]
        )
        return Response(to_link(link))
