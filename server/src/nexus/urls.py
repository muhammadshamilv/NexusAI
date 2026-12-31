from django.db import connection
from django.urls import path
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from accounts.routes import CsrfRoute, MeRoute, SignInRoute, SignOutRoute
from cases.routes import CaseDetailRoute, CaseListRoute


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def health(request):
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return Response({"status": "ok", "database": "connected"})


urlpatterns = [
    path("api/health", health),
    path("api/auth/csrf", CsrfRoute.as_view()),
    path("api/auth/sign-in", SignInRoute.as_view()),
    path("api/auth/sign-out", SignOutRoute.as_view()),
    path("api/auth/me", MeRoute.as_view()),
    path("api/cases", CaseListRoute.as_view()),
    path("api/cases/<uuid:case_id>", CaseDetailRoute.as_view()),
]
