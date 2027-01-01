from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.utils import require_permission
from cases.query import CaseQueryService

from .query import DashboardQueryService


class DashboardRoute(APIView):
    @require_permission("case.view")
    def get(self, request: Request, case_id) -> Response:
        case = CaseQueryService.get_for_member(case_id, request.user.id)
        return Response(DashboardQueryService.for_case(case.id))


class HomeDashboardRoute(APIView):
    @require_permission("case.view")
    def get(self, request: Request) -> Response:
        return Response(DashboardQueryService.for_user(request.user.id))
