from django.db import connection
from django.urls import path
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from accounts.routes import CsrfRoute, MeRoute, SignInRoute, SignOutRoute
from cases.routes import CaseDetailRoute, CaseListRoute
from observations.routes import ObservationListRoute
from processing.routes import EvidenceRetryRoute
from evidence.routes import (
    CameraListRoute,
    EvidenceDetailRoute,
    EvidenceFileRoute,
    EvidenceListRoute,
    EvidenceWithdrawRoute,
)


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
    path("api/cases/<uuid:case_id>/evidence", EvidenceListRoute.as_view()),
    path("api/cases/<uuid:case_id>/evidence/<uuid:evidence_id>", EvidenceDetailRoute.as_view()),
    path("api/cases/<uuid:case_id>/evidence/<uuid:evidence_id>/file", EvidenceFileRoute.as_view()),
    path("api/cases/<uuid:case_id>/evidence/<uuid:evidence_id>/withdraw", EvidenceWithdrawRoute.as_view()),
    path("api/cases/<uuid:case_id>/evidence/<uuid:evidence_id>/retry", EvidenceRetryRoute.as_view()),
    path("api/cases/<uuid:case_id>/cameras", CameraListRoute.as_view()),
    path("api/cases/<uuid:case_id>/observations", ObservationListRoute.as_view()),
]
