import mimetypes

from django.http import FileResponse
from rest_framework.exceptions import NotFound
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.utils import require_permission
from cases.query import CaseQueryService

from .files import safe_absolute_path
from .mutation import EvidenceMutationService
from .query import EvidenceQueryService
from .schemas import CreateCameraInput, UploadEvidenceInput, WithdrawEvidenceInput
from .utils import to_camera, to_evidence_detail, to_evidence_summary


class EvidenceListRoute(APIView):
    @require_permission("case.view")
    def get(self, request: Request, case_id) -> Response:
        case = CaseQueryService.get_for_member(case_id, request.user.id)
        items = EvidenceQueryService.list_for_case(case.id)
        return Response([to_evidence_summary(item) for item in items])

    @require_permission("evidence.upload")
    def post(self, request: Request, case_id) -> Response:
        case = CaseQueryService.get_for_member(case_id, request.user.id)
        data = UploadEvidenceInput(data=request.data)
        data.is_valid(raise_exception=True)
        item = EvidenceMutationService.create(request.user.id, case, dict(data.validated_data))
        return Response(to_evidence_detail(item), status=201)


class EvidenceDetailRoute(APIView):
    @require_permission("case.view")
    def get(self, request: Request, case_id, evidence_id) -> Response:
        case = CaseQueryService.get_for_member(case_id, request.user.id)
        item = EvidenceQueryService.get_in_case(case.id, evidence_id)
        EvidenceMutationService.record_opened(request.user.id, item)
        return Response(to_evidence_detail(item))


class EvidenceFileRoute(APIView):
    """No public address for files: the server checks access, then sends the file."""

    @require_permission("case.view")
    def get(self, request: Request, case_id, evidence_id):
        case = CaseQueryService.get_for_member(case_id, request.user.id)
        item = EvidenceQueryService.get_in_case(case.id, evidence_id)
        if not item.file_path:
            raise NotFound("This evidence has no file.")
        path = safe_absolute_path(item.file_path)
        if not path.exists():
            raise NotFound("The file is missing from storage.")
        EvidenceMutationService.record_opened(request.user.id, item)
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        return FileResponse(open(path, "rb"), content_type=content_type)


class EvidenceWithdrawRoute(APIView):
    @require_permission("evidence.withdraw")
    def post(self, request: Request, case_id, evidence_id) -> Response:
        case = CaseQueryService.get_for_member(case_id, request.user.id)
        EvidenceQueryService.get_in_case(case.id, evidence_id)  # not in this case -> not found
        data = WithdrawEvidenceInput(data=request.data)
        data.is_valid(raise_exception=True)
        item = EvidenceMutationService.withdraw(
            request.user.id, case, evidence_id, data.validated_data["reason"]
        )
        return Response(to_evidence_detail(item))


class CameraListRoute(APIView):
    @require_permission("case.view")
    def get(self, request: Request, case_id) -> Response:
        case = CaseQueryService.get_for_member(case_id, request.user.id)
        return Response([to_camera(c) for c in EvidenceQueryService.cameras_for_case(case.id)])

    @require_permission("evidence.upload")
    def post(self, request: Request, case_id) -> Response:
        case = CaseQueryService.get_for_member(case_id, request.user.id)
        data = CreateCameraInput(data=request.data)
        data.is_valid(raise_exception=True)
        camera = EvidenceMutationService.create_camera(request.user.id, case, dict(data.validated_data))
        return Response(to_camera(camera), status=201)
