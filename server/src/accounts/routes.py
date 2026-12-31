from django.middleware.csrf import get_token
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import LoginOutcome
from .mutation import AuthMutationService
from .schemas import SignInInput
from .utils import to_current_user

OUTCOME_STATUS = {
    LoginOutcome.LOCKED: 423,
    LoginOutcome.DISABLED: 403,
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
