from django.middleware.csrf import get_token
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import LoginOutcome
from .mutation import AccessMutationService, AuthMutationService, UserMutationService
from .query import AccountQueryService
from .schemas import ApproveInput, ChangePasswordInput, RequestAccessInput, ResetPasswordInput, SignInInput, UpdateUserInput
from .utils import REQUEST_RECEIVED_SENTENCE, require_permission, to_current_user, to_user_row

OUTCOME_STATUS = {
    LoginOutcome.LOCKED: 423,
    LoginOutcome.DISABLED: 403,
    LoginOutcome.PENDING: 403,
    LoginOutcome.REJECTED: 403,
}


class CsrfRoute(APIView):
    """The page calls this first, to receive the CSRF cookie."""

    authentication_classes: list = []
    permission_classes = [AllowAny]

    def get(self, request: Request) -> Response:
        get_token(request)
        return Response({"detail": "ok"})


class SignInRoute(APIView):
    authentication_classes: list = []
    permission_classes = [AllowAny]

    def post(self, request: Request) -> Response:
        # Every write needs the CSRF token, sign-in included.
        SessionAuthentication().enforce_csrf(request)
        data = SignInInput(data=request.data)
        data.is_valid(raise_exception=True)
        result = AuthMutationService.sign_in(
            request._request,
            data.validated_data["email"],
            data.validated_data["password"],
            request.META.get("REMOTE_ADDR"),
        )
        if result.user is None:
            status = OUTCOME_STATUS.get(result.outcome, 401)
            return Response({"detail": result.message}, status=status)
        return Response(to_current_user(result.user))


class SignOutRoute(APIView):
    def post(self, request: Request) -> Response:
        AuthMutationService.sign_out(request._request)
        return Response(status=204)


class MeRoute(APIView):
    def get(self, request: Request) -> Response:
        return Response(to_current_user(request.user))


class ChangePasswordRoute(APIView):
    def post(self, request: Request) -> Response:
        data = ChangePasswordInput(data=request.data)
        data.is_valid(raise_exception=True)
        AuthMutationService.change_password(
            request._request, data.validated_data["current_password"], data.validated_data["new_password"]
        )
        return Response(status=204)


class UserListRoute(APIView):
    @require_permission("users.manage")
    def get(self, request: Request) -> Response:
        return Response([to_user_row(u) for u in AccountQueryService.list_users()])


class UserDetailRoute(APIView):
    @require_permission("users.manage")
    def patch(self, request: Request, user_id) -> Response:
        data = UpdateUserInput(data=request.data)
        data.is_valid(raise_exception=True)
        user = UserMutationService.update(request.user.id, user_id, dict(data.validated_data))
        return Response(to_user_row(user))


class UserApproveRoute(APIView):
    @require_permission("users.manage")
    def post(self, request: Request, user_id) -> Response:
        data = ApproveInput(data=request.data)
        data.is_valid(raise_exception=True)
        return Response(to_user_row(AccessMutationService.approve(request.user.id, user_id, data.validated_data["role_id"])))


class UserRejectRoute(APIView):
    @require_permission("users.manage")
    def post(self, request: Request, user_id) -> Response:
        return Response(to_user_row(AccessMutationService.reject(request.user.id, user_id)))


class UserResetCodeRoute(APIView):
    @require_permission("users.manage")
    def post(self, request: Request, user_id) -> Response:
        return Response({"code": AccessMutationService.allow_reset(request.user.id, user_id), "minutes": 30})


class RequestAccessRoute(APIView):
    authentication_classes: list = []
    permission_classes = [AllowAny]

    def post(self, request: Request) -> Response:
        SessionAuthentication().enforce_csrf(request)
        data = RequestAccessInput(data=request.data)
        data.is_valid(raise_exception=True)
        AccessMutationService.request(dict(data.validated_data))
        return Response({"detail": REQUEST_RECEIVED_SENTENCE}, status=202)  # the same answer whoever asks


class ResetPasswordRoute(APIView):
    authentication_classes: list = []
    permission_classes = [AllowAny]

    def post(self, request: Request) -> Response:
        SessionAuthentication().enforce_csrf(request)
        data = ResetPasswordInput(data=request.data)
        data.is_valid(raise_exception=True)
        AccessMutationService.reset_password(**data.validated_data)
        return Response(status=204)


class RoleListRoute(APIView):
    @require_permission("users.manage")
    def get(self, request: Request) -> Response:
        return Response(AccountQueryService.list_roles())
