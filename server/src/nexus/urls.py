from django.contrib import admin
from django.db import connection
from django.urls import path
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from accounts.routes import (
    ChangePasswordRoute,
    CsrfRoute,
    MeRoute,
    RequestAccessRoute,
    ResetPasswordRoute,
    RoleListRoute,
    SignInRoute,
    SignOutRoute,
    UserApproveRoute,
    UserDetailRoute,
    UserListRoute,
    UserRejectRoute,
    UserResetCodeRoute,
)
from cases.routes import CaseArchiveRoute, CaseDetailRoute, CaseRestoreRoute, CaseListRoute, CaseMemberDetailRoute, CaseMemberListRoute
from dashboard.routes import DashboardRoute, HomeDashboardRoute
from graph.routes import GraphRoute
from registry.routes import ActivateRoute, ModelVersionListRoute, RegisterRoute
from similarity.routes import SimilarCasesRoute
from search.routes import SearchFeedbackRoute, SearchHelpRoute, SearchKeptRoute, SearchRoute
from peoplelabel.routes import PersonLabelNextRoute, PersonLabelRecordRoute, PersonLabelSummaryRoute
from colourcheck.routes import ColourCheckNextRoute, ColourCheckRecordRoute, ColourCheckSummaryRoute
from correlation.routes import LinkListRoute, LinkRefreshRoute, LinkReviewRoute, SceneListRoute
from observations.routes import ObservationListRoute
from processing.routes import EvidenceEditRoute, EvidenceRetryRoute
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
    path("admin/", admin.site.urls),
    path("api/health", health),
    path("api/auth/csrf", CsrfRoute.as_view()),
    path("api/auth/sign-in", SignInRoute.as_view()),
    path("api/auth/request-access", RequestAccessRoute.as_view()),
    path("api/auth/reset-password", ResetPasswordRoute.as_view()),
    path("api/auth/sign-out", SignOutRoute.as_view()),
    path("api/auth/me", MeRoute.as_view()),
    path("api/auth/change-password", ChangePasswordRoute.as_view()),
    path("api/users", UserListRoute.as_view()),
    path("api/users/<uuid:user_id>", UserDetailRoute.as_view()),
    path("api/users/<uuid:user_id>/approve", UserApproveRoute.as_view()),
    path("api/users/<uuid:user_id>/reject", UserRejectRoute.as_view()),
    path("api/users/<uuid:user_id>/reset-code", UserResetCodeRoute.as_view()),
    path("api/roles", RoleListRoute.as_view()),
    path("api/cases", CaseListRoute.as_view()),
    path("api/cases/<uuid:case_id>", CaseDetailRoute.as_view()),
    path("api/cases/<uuid:case_id>/archive", CaseArchiveRoute.as_view()),
    path("api/cases/<uuid:case_id>/restore", CaseRestoreRoute.as_view()),
    path("api/cases/<uuid:case_id>/members", CaseMemberListRoute.as_view()),
    path("api/cases/<uuid:case_id>/members/<uuid:user_id>", CaseMemberDetailRoute.as_view()),
    path("api/cases/<uuid:case_id>/evidence", EvidenceListRoute.as_view()),
    path("api/cases/<uuid:case_id>/evidence/<uuid:evidence_id>", EvidenceDetailRoute.as_view()),
    path("api/cases/<uuid:case_id>/evidence/<uuid:evidence_id>/file", EvidenceFileRoute.as_view()),
    path("api/cases/<uuid:case_id>/evidence/<uuid:evidence_id>/withdraw", EvidenceWithdrawRoute.as_view()),
    path("api/cases/<uuid:case_id>/evidence/<uuid:evidence_id>/retry", EvidenceRetryRoute.as_view()),
    path("api/cases/<uuid:case_id>/evidence/<uuid:evidence_id>/edit", EvidenceEditRoute.as_view()),
    path("api/cases/<uuid:case_id>/cameras", CameraListRoute.as_view()),
    path("api/cases/<uuid:case_id>/observations", ObservationListRoute.as_view()),
    path("api/cases/<uuid:case_id>/colour-checks/next", ColourCheckNextRoute.as_view()),
    path("api/cases/<uuid:case_id>/colour-checks/summary", ColourCheckSummaryRoute.as_view()),
    path("api/cases/<uuid:case_id>/colour-checks", ColourCheckRecordRoute.as_view()),
    path("api/cases/<uuid:case_id>/people-labels/next", PersonLabelNextRoute.as_view()),
    path("api/cases/<uuid:case_id>/people-labels/summary", PersonLabelSummaryRoute.as_view()),
    path("api/cases/<uuid:case_id>/people-labels", PersonLabelRecordRoute.as_view()),
    path("api/dashboard", HomeDashboardRoute.as_view()),
    path("api/cases/<uuid:case_id>/dashboard", DashboardRoute.as_view()),
    path("api/cases/<uuid:case_id>/graph", GraphRoute.as_view()),
    path("api/model-versions", ModelVersionListRoute.as_view()),
    path("api/model-versions/register", RegisterRoute.as_view()),
    path("api/model-versions/<int:version_id>/activate", ActivateRoute.as_view()),
    path("api/cases/<uuid:case_id>/similar", SimilarCasesRoute.as_view()),
    path("api/cases/<uuid:case_id>/search", SearchRoute.as_view()),
    path("api/cases/<uuid:case_id>/search-help", SearchHelpRoute.as_view()),
    path("api/cases/<uuid:case_id>/search-kept", SearchKeptRoute.as_view()),
    path("api/cases/<uuid:case_id>/search/<uuid:search_id>/feedback", SearchFeedbackRoute.as_view()),
    path("api/cases/<uuid:case_id>/links", LinkListRoute.as_view()),
    path("api/cases/<uuid:case_id>/links/scenes", SceneListRoute.as_view()),
    path("api/cases/<uuid:case_id>/links/refresh", LinkRefreshRoute.as_view()),
    path("api/cases/<uuid:case_id>/links/<uuid:link_id>/review", LinkReviewRoute.as_view()),
]
