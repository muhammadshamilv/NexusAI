from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.utils import require_permission

from .mutation import CaseMutationService
from .query import CaseQueryService
from .schemas import AddMemberInput, CreateCaseInput, UpdateCaseInput
from .utils import to_case_detail, to_case_summary, to_member


class CaseListRoute(APIView):
    @require_permission("case.view")
    def get(self, request: Request) -> Response:
        cases = CaseQueryService.list_for(request.user.id, archived=request.query_params.get("archived") == "1")
        return Response([to_case_summary(case) for case in cases])

    @require_permission("case.create")
    def post(self, request: Request) -> Response:
        data = CreateCaseInput(data=request.data)
        data.is_valid(raise_exception=True)
        case = CaseMutationService.create(request.user.id, data.validated_data)
        return Response(to_case_detail(case), status=201)


class CaseDetailRoute(APIView):
    @require_permission("case.view")
    def get(self, request: Request, case_id) -> Response:
        case = CaseQueryService.get_for_member(case_id, request.user.id)
        return Response(to_case_detail(case))

    @require_permission("case.manage")
    def patch(self, request: Request, case_id) -> Response:
        CaseQueryService.get_for_member(case_id, request.user.id)  # not a member -> not found
        data = UpdateCaseInput(data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        case = CaseMutationService.update(request.user.id, case_id, dict(data.validated_data))
        return Response(to_case_detail(case))


class CaseArchiveRoute(APIView):
    @require_permission("case.manage")
    def post(self, request: Request, case_id) -> Response:
        CaseQueryService.get_for_member(case_id, request.user.id)  # not a member -> not found
        return Response(to_case_detail(CaseMutationService.archive(request.user.id, case_id)))


class CaseRestoreRoute(APIView):
    @require_permission("case.manage")
    def post(self, request: Request, case_id) -> Response:
        CaseQueryService.get_for_member(case_id, request.user.id)
        return Response(to_case_detail(CaseMutationService.restore(request.user.id, case_id)))


class CaseMemberListRoute(APIView):
    @require_permission("case.view")
    def get(self, request: Request, case_id) -> Response:
        case = CaseQueryService.get_for_member(case_id, request.user.id)
        return Response([to_member(m) for m in CaseQueryService.members_of(case.id)])

    @require_permission("case.manage")
    def post(self, request: Request, case_id) -> Response:
        case = CaseQueryService.get_for_member(case_id, request.user.id)
        data = AddMemberInput(data=request.data)
        data.is_valid(raise_exception=True)
        member = CaseMutationService.add_member(
            request.user.id, case, data.validated_data["email"], data.validated_data["is_lead"]
        )
        return Response(to_member(member), status=201)


class CaseMemberDetailRoute(APIView):
    @require_permission("case.manage")
    def delete(self, request: Request, case_id, user_id) -> Response:
        case = CaseQueryService.get_for_member(case_id, request.user.id)
        CaseMutationService.remove_member(request.user.id, case, user_id)
        return Response(status=204)
