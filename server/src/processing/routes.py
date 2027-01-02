from rest_framework import serializers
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


class EditEvidenceInput(serializers.Serializer):
    title = serializers.CharField(max_length=150, required=False)
    witness_label = serializers.CharField(max_length=60, required=False)
    recorded_at = serializers.DateTimeField(required=False)
    camera_id = serializers.UUIDField(required=False, allow_null=True)


class EvidenceEditRoute(APIView):
    @require_permission("evidence.upload")
    def post(self, request: Request, case_id, evidence_id) -> Response:
        case = CaseQueryService.get_for_member(case_id, request.user.id)
        EvidenceQueryService.get_in_case(case.id, evidence_id)
        data = EditEvidenceInput(data=request.data)
        data.is_valid(raise_exception=True)
        item = ProcessingMutationService.edit_details(request.user.id, case, evidence_id, dict(data.validated_data))
        return Response(to_evidence_summary(item))
