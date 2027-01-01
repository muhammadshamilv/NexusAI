from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.utils import require_permission
from cases.query import CaseQueryService
from observations.utils import to_observation

from .mutation import ColourCheckMutationService
from .query import ColourCheckQueryService
from .schemas import CheckInput


class ColourCheckNextRoute(APIView):
    @require_permission("case.view")
    def get(self, request: Request, case_id) -> Response:
        case = CaseQueryService.get_for_member(case_id, request.user.id)
        item = ColourCheckQueryService.next_item(case.id)
        if item is None:
            return Response({"item": None})
        return Response({"item": {
            "observation": to_observation(item["observation"]), "part": item["part"], "value": item["value"],
            "left": item["left"],
        }})


class ColourCheckSummaryRoute(APIView):
    @require_permission("case.view")
    def get(self, request: Request, case_id) -> Response:
        case = CaseQueryService.get_for_member(case_id, request.user.id)
        return Response(ColourCheckQueryService.summary(case.id))


class ColourCheckRecordRoute(APIView):
    @require_permission("analysis.review")
    def post(self, request: Request, case_id) -> Response:
        case = CaseQueryService.get_for_member(case_id, request.user.id)
        data = CheckInput(data=request.data)
        data.is_valid(raise_exception=True)
        d = data.validated_data
        ColourCheckMutationService.record(
            request.user.id, case.id, d["observation_id"], d["part"], d["verdict"], d["correct_value"]
        )
        return Response(ColourCheckQueryService.summary(case.id), status=201)
