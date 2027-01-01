from django.shortcuts import get_object_or_404
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.utils import require_permission

from .models import ModelVersion
from .mutation import RegistryMutationService
from .query import RegistryQueryService


class ModelVersionListRoute(APIView):
    @require_permission("models.manage")
    def get(self, request: Request) -> Response:
        return Response(RegistryQueryService.list_models())


class RegisterRoute(APIView):
    @require_permission("models.manage")
    def post(self, request: Request) -> Response:
        changes = RegistryMutationService.register_current(request.user.id, bool(request.data.get("confirm")))
        return Response({"changes": changes, **RegistryQueryService.list_models()})


class ActivateRoute(APIView):
    @require_permission("models.manage")
    def post(self, request: Request, version_id: int) -> Response:
        get_object_or_404(ModelVersion, id=version_id)
        RegistryMutationService.activate(request.user.id, version_id, bool(request.data.get("confirm")))
        return Response(RegistryQueryService.list_models())
