from typing import Any

from django.db.models import BooleanField, CharField, IntegerField, QuerySet, Value
from django_filters import FilterSet
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.mixins import ListModelMixin
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.viewsets import GenericViewSet

from application.audit_trail.api.filters import (
    InstanceAuditEventFilter,
    ProductAuditEventFilter,
)
from application.audit_trail.api.serializers import (
    AuditEventSerializer,
    ProductAuditEventSerializer,
)
from application.audit_trail.models import Instance_Audit_Event, Product_Audit_Event
from application.audit_trail.queries.instance_audit_event import (
    get_instance_audit_events,
)
from application.audit_trail.queries.product_audit_event import (
    get_product_audit_events,
)
from application.authorization.services.authorization import (
    user_has_permission_or_403,
)
from application.authorization.services.roles_permissions import Permissions
from application.core.queries.product import get_product_by_id


class ProductAuditEventViewSet(GenericViewSet, ListModelMixin):
    serializer_class = ProductAuditEventSerializer
    filterset_class = ProductAuditEventFilter
    permission_classes = (IsAuthenticated,)
    queryset = Product_Audit_Event.objects.none()
    filter_backends = [SearchFilter, DjangoFilterBackend]
    search_fields = ["object_name"]

    def get_queryset(self) -> QuerySet[Product_Audit_Event]:
        return get_product_audit_events()

    @extend_schema(
        parameters=[
            OpenApiParameter(
                name="product",
                location=OpenApiParameter.QUERY,
                type=int,
                description="Required for all users except superusers",
            ),
        ],
    )
    def list(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        # The permission depends on the role in the product, superusers can also see the events of deleted products
        if not request.user.is_superuser:
            product_id = str(request.query_params.get("product", ""))
            if not product_id.isdigit():
                raise ValidationError("Product is required")
            product = get_product_by_id(int(product_id))
            if not product:
                raise ValidationError(f"Product {product_id} does not exist")
            user_has_permission_or_403(product, Permissions.Product_Audit_Trail_View)

        return super().list(request, *args, **kwargs)


AUDIT_EVENT_COLUMNS = (
    "id",
    "scope",
    "created",
    "user",
    "user_full_name",
    "object_type",
    "object_id",
    "object_name",
    "action",
    "changes",
    "product",
    "product_name",
    "is_product_group",
)


def _filter(filterset: FilterSet) -> QuerySet:
    # Like DjangoFilterBackend, otherwise invalid filters are silently ignored and all events are returned
    if not filterset.is_valid():
        raise ValidationError(filterset.errors)
    return filterset.qs


class AuditEventViewSet(GenericViewSet, ListModelMixin):
    serializer_class = AuditEventSerializer
    permission_classes = (IsAuthenticated,)
    queryset = Instance_Audit_Event.objects.none()
    # The other filters are applied to each table before the union, see get_queryset
    filter_backends = [OrderingFilter]
    search_fields = ["object_name"]
    ordering_fields = ["created", "product_name", "user_full_name", "object_type", "object_name", "action"]
    ordering = ["-created", "-id"]

    def get_queryset(self) -> QuerySet:
        scope = self.request.query_params.get("scope", "")
        params = self.request.query_params.copy()
        params.pop("ordering", None)

        querysets = []
        if scope != "instance":
            product_events = _filter(ProductAuditEventFilter(params, queryset=get_product_audit_events()))
            product_events = SearchFilter().filter_queryset(self.request, product_events, self)
            querysets.append(
                product_events.order_by()
                .annotate(scope=Value("product", output_field=CharField()))
                .values(*AUDIT_EVENT_COLUMNS)
            )
        # Instance events have no product, the product filters only restrict the instance events when all are shown
        if scope != "product" and (scope == "instance" or not (params.get("product") or params.get("product_name"))):
            instance_events = _filter(InstanceAuditEventFilter(params, queryset=get_instance_audit_events()))
            instance_events = SearchFilter().filter_queryset(self.request, instance_events, self)
            querysets.append(
                instance_events.order_by()
                .annotate(
                    scope=Value("instance", output_field=CharField()),
                    product=Value(None, output_field=IntegerField()),
                    product_name=Value("", output_field=CharField()),
                    is_product_group=Value(False, output_field=BooleanField()),
                )
                .values(*AUDIT_EVENT_COLUMNS)
            )

        if not querysets:
            return Instance_Audit_Event.objects.none()
        if len(querysets) == 1:
            return querysets[0]
        return querysets[0].union(querysets[1], all=True)

    @extend_schema(
        parameters=[
            OpenApiParameter(
                name="scope",
                location=OpenApiParameter.QUERY,
                type=str,
                enum=["all", "instance", "product"],
                description="All events (default), only events of the instance or only events of products",
            ),
        ],
    )
    def list(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        if not request.user.is_superuser:
            raise PermissionDenied("You must be superuser to view the audit trail")

        return super().list(request, *args, **kwargs)
