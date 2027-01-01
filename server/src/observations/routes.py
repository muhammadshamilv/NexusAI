from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.utils import require_permission
from cases.query import CaseQueryService
from colourcheck.query import checked_colours, with_checks

from .query import ObservationQueryService
from .utils import to_observation


class ObservationListRoute(APIView):
    @require_permission("case.view")
    def get(self, request: Request, case_id) -> Response:
        case = CaseQueryService.get_for_member(case_id, request.user.id)
        rows = ObservationQueryService.list_for_case(case.id, request.query_params.get("evidence"))
        checks = checked_colours(case.id)
        out = []
        for row in rows:
            item = to_observation(row)
            item["attributes"] = with_checks(item["attributes"], checks.get(str(row.id)))
            out.append(item)
        return Response(out)
