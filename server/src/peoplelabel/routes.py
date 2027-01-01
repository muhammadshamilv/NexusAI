from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.utils import require_permission
from cases.query import CaseQueryService
from observations.utils import to_observation

from .mutation import PersonLabelMutationService
from .query import PersonLabelQueryService
from .schemas import LabelInput


class PersonLabelNextRoute(APIView):
    @require_permission("case.view")
    def get(self, request: Request, case_id) -> Response:
        case = CaseQueryService.get_for_member(case_id, request.user.id)
        item = PersonLabelQueryService.next_item(case.id)
        if item is None:
            return Response({"item": None})
        return Response({"item": {"observation": to_observation(item["observation"]), "left": item["left"]}})


class PersonLabelSummaryRoute(APIView):
    @require_permission("case.view")
    def get(self, request: Request, case_id) -> Response:
        case = CaseQueryService.get_for_member(case_id, request.user.id)
        return Response(PersonLabelQueryService.summary(case.id))


class PersonLabelRecordRoute(APIView):
    @require_permission("analysis.review")
    def post(self, request: Request, case_id) -> Response:
        case = CaseQueryService.get_for_member(case_id, request.user.id)
        data = LabelInput(data=request.data)
        data.is_valid(raise_exception=True)
        d = data.validated_data
        PersonLabelMutationService.record(
            request.user.id, case.id, d["observation_id"], d["upper_type"], d["lower_type"], d["carried"],
            d["headwear"], d["sentence"],
        )
        return Response(PersonLabelQueryService.summary(case.id), status=201)
