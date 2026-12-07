from django.db.models.query import QuerySet
from django.http import FileResponse
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer
from rest_framework.viewsets import ModelViewSet

from application.access_control.api.serializers import (
    AuthorizationGroupNameSerializer,
    UserNameSerializer,
)
from application.access_control.services.current_user import get_current_user
from application.reports.api.filters import ReportFilter
from application.reports.api.serializers import (
    ReportColumnSerializer,
    ReportSerializer,
)
from application.reports.models import Report
from application.reports.queries.report import get_own_reports, get_reports
from application.reports.services.report import (
    get_authorization_groups_to_share,
    get_columns,
    get_users_to_share,
    run_report,
)


class ReportViewSet(ModelViewSet):
    serializer_class = ReportSerializer
    filterset_class = ReportFilter
    filter_backends = [DjangoFilterBackend]
    permission_classes = (IsAuthenticated,)
    queryset = Report.objects.none()

    def get_queryset(self) -> QuerySet[Report]:
        # Users the report is shared with may see and run it, but not change it
        if self.action in ("update", "partial_update", "destroy"):
            return get_own_reports()
        return get_reports().select_related("user")

    def perform_create(self, serializer: BaseSerializer) -> None:
        serializer.save(user=get_current_user())

    @extend_schema(methods=["GET"], responses={200: None})
    @action(detail=True, methods=["get"])
    def run(self, request: Request, pk: int) -> FileResponse:  # pylint: disable=unused-argument
        # pk is needed in the signature
        return run_report(self.get_object())

    @extend_schema(
        methods=["GET"],
        responses={200: ReportColumnSerializer(many=True)},
        parameters=[OpenApiParameter(name="entity", type=str, required=True)],
    )
    @action(detail=False, methods=["get"], pagination_class=None)
    def columns(self, request: Request) -> Response:
        columns = get_columns(request.query_params.get("entity", ""))
        return Response(ReportColumnSerializer(columns, many=True).data)

    @extend_schema(
        methods=["GET"],
        responses={200: UserNameSerializer(many=True)},
        parameters=[OpenApiParameter(name="query", type=str, required=False)],
    )
    @action(detail=False, methods=["get"], pagination_class=None)
    def share_users(self, request: Request) -> Response:
        # shortcut: lists all users when the query has no product, add search and paging if that gets too long
        users = get_users_to_share(request.query_params.get("query", "")).order_by("full_name")
        return Response(UserNameSerializer(users, many=True).data)

    @extend_schema(
        methods=["GET"],
        responses={200: AuthorizationGroupNameSerializer(many=True)},
        parameters=[OpenApiParameter(name="query", type=str, required=False)],
    )
    @action(detail=False, methods=["get"], pagination_class=None)
    def share_authorization_groups(self, request: Request) -> Response:
        authorization_groups = get_authorization_groups_to_share(request.query_params.get("query", "")).order_by("name")
        return Response(AuthorizationGroupNameSerializer(authorization_groups, many=True).data)
