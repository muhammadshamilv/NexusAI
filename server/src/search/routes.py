from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.utils import require_permission
from cases.query import CaseQueryService

from .help import SearchHelpService
from .schemas import FeedbackInput, SearchInput
from .service import FeedbackService, SearchService


class SearchRoute(APIView):
    @require_permission("analysis.search")
    def post(self, request: Request, case_id) -> Response:
        case = CaseQueryService.get_for_member(case_id, request.user.id)
        data = SearchInput(data=request.data)
        data.is_valid(raise_exception=True)
        return Response(SearchService.run(request.user.id, case, data.validated_data["query"], data.validated_data["kind"]))


class SearchFeedbackRoute(APIView):
    @require_permission("analysis.review")
    def post(self, request: Request, case_id, search_id) -> Response:
        case = CaseQueryService.get_for_member(case_id, request.user.id)
        data = FeedbackInput(data=request.data)
        data.is_valid(raise_exception=True)
        v = data.validated_data
        return Response(FeedbackService.give(request.user.id, case, search_id, v["observation_id"], v["decision"], v["note"]), status=201)


class SearchHelpRoute(APIView):
    @require_permission("case.view")
    def get(self, request: Request, case_id) -> Response:
        case = CaseQueryService.get_for_member(case_id, request.user.id)
        return Response(SearchHelpService.for_case(case.id))


class SearchKeptRoute(APIView):
    @require_permission("case.view")
    def get(self, request: Request, case_id) -> Response:
        case = CaseQueryService.get_for_member(case_id, request.user.id)
        return Response(FeedbackService.kept(case.id))
