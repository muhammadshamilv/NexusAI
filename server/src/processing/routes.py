from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.utils import require_permission
from cases.query import CaseQueryService
from evidence.query import EvidenceQueryService
from evidence.utils import to_evidence_summary

from .mutation import ProcessingMutationService


class EvidenceRetryRoute(APIView):
    @require_permission("evidence.upload")
    def post(self, request: Request, case_id, evidence_id) -> Response:
        case = CaseQueryService.get_for_member(case_id, request.user.id)
        EvidenceQueryService.get_in_case(case.id, evidence_id)
        item = ProcessingMutationService.retry(request.user.id, case, evidence_id)
        return Response(to_evidence_summary(item))
