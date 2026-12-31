import mimetypes
import re

from django.http import FileResponse, HttpResponse, StreamingHttpResponse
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


def serve_file(request, path, content_type: str):
    """Send a file. A video player asks for one piece at a time (Range), so skipping works."""
    size = path.stat().st_size
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", request.headers.get("Range", "").strip())
    if not match or not (match.group(1) or match.group(2)):
        response = FileResponse(open(path, "rb"), content_type=content_type)
        response["Accept-Ranges"] = "bytes"
        return response
    if match.group(1):
        start = int(match.group(1))
        end = int(match.group(2)) if match.group(2) else size - 1
    else:  # "the last N bytes"
        start, end = max(0, size - int(match.group(2))), size - 1
    end = min(end, size - 1)
    if start > end or start >= size:
        response = HttpResponse(status=416)
        response["Content-Range"] = f"bytes */{size}"
        return response

    def pieces():
        with open(path, "rb") as source:
            source.seek(start)
            left = end - start + 1
            while left > 0:
                chunk = source.read(min(1024 * 1024, left))
                if not chunk:
                    break
                left -= len(chunk)
                yield chunk

    response = StreamingHttpResponse(pieces(), status=206, content_type=content_type)
    response["Content-Range"] = f"bytes {start}-{end}/{size}"
    response["Content-Length"] = str(end - start + 1)
    response["Accept-Ranges"] = "bytes"
    return response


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
        # A video is shown from its browser-friendly copy. "?original=1" gives the file as uploaded.
        use_copy = bool(item.playable_path) and request.query_params.get("original") != "1"
        path = safe_absolute_path(item.playable_path if use_copy else item.file_path)
        if not path.exists():
            raise NotFound("The file is missing from storage.")
        if not request.headers.get("Range"):  # a player's follow-up pieces are not logged again
            EvidenceMutationService.record_opened(request.user.id, item)
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        return serve_file(request, path, content_type)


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
