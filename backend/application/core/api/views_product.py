import logging
from typing import Any, cast

from django.db.models import QuerySet
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.filters import SearchFilter
from rest_framework.mixins import CreateModelMixin, ListModelMixin, RetrieveModelMixin
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer
from rest_framework.status import (
    HTTP_200_OK,
    HTTP_201_CREATED,
    HTTP_204_NO_CONTENT,
    HTTP_400_BAD_REQUEST,
    HTTP_403_FORBIDDEN,
    HTTP_409_CONFLICT,
)
from rest_framework.viewsets import GenericViewSet, ModelViewSet, ViewSet

from application.access_control.api.serializers import (
    ApiTokenCreateResponseSerializer,
)
from application.access_control.queries.api_token import get_api_token_by_id
from application.access_control.services.user_api_token import (
    get_product_id_from_api_token_user_name,
)
from application.authorization.services.authorization import user_has_permission_or_403
from application.authorization.services.roles_permissions import Permissions
from application.commons.models import Settings
from application.commons.services.export import excel_response
from application.commons.services.log_message import format_log_message
from application.core.api.filters import (
    BranchFilter,
    ProductAuthorizationGroupMemberFilter,
    ProductFilter,
    ProductGroupFilter,
    ProductInvitationFilter,
    ProductMemberFilter,
    ServiceFilter,
)
from application.core.api.permissions import (
    UserHasBranchPermission,
    UserHasProductAuthorizationGroupMemberPermission,
    UserHasProductGroupPermission,
    UserHasProductInvitationPermission,
    UserHasProductMemberPermission,
    UserHasProductPermission,
    UserHasServicePermission,
)
from application.core.api.serializers_invitation import ProductInvitationSerializer
from application.core.api.serializers_observation import (
    ObservationBulkAssessmentSerializer,
    ObservationBulkDeleteSerializer,
    ObservationBulkMarkDuplicatesSerializer,
)
from application.core.api.serializers_others import (
    BranchNameSerializer,
    BranchSerializer,
    ServiceNameSerializer,
    ServiceSerializer,
)
from application.core.api.serializers_product import (
    ProductApiTokenSerializer,
    ProductAuthorizationGroupMemberSerializer,
    ProductGroupListSerializer,
    ProductGroupSerializer,
    ProductListSerializer,
    ProductMemberSerializer,
    ProductNameSerializer,
    ProductSerializer,
    SecurityGateCountSerializer,
)
from application.core.models import (
    Branch,
    Observation,
    Product,
    Product_Authorization_Group_Member,
    Product_Invitation,
    Product_Member,
    Service,
)
from application.core.queries.branch import get_branches
from application.core.queries.product import (
    get_product_by_id,
    get_products,
    populate_product_count_annotations,
    populate_product_group_product_counts,
)
from application.core.queries.product_invitation import get_product_invitations
from application.core.queries.product_member import (
    get_product_authorization_group_members,
    get_product_member,
    get_product_members,
)
from application.core.queries.service import get_services
from application.core.services.export_observations import (
    export_observations_csv_for_product,
    export_observations_excel_for_product,
)
from application.core.services.observations_bulk_actions import (
    observations_bulk_assessment,
    observations_bulk_delete,
    observations_bulk_mark_duplicates,
)
from application.core.services.product_api_token import (
    create_product_api_token,
    get_product_api_tokens,
    revoke_product_api_token,
)
from application.core.services.security_gate import explain_security_gate
from application.core.types import Product_Invitation_Status, Status
from application.crypto_assets.api.serializers import CryptoAssetBulkDeleteSerializer
from application.crypto_assets.services.crypto_asset import crypto_assets_bulk_delete
from application.issue_tracker.services.issue_tracker import (
    push_observations_to_issue_tracker,
)
from application.licenses.api.serializers import LicenseComponentBulkDeleteSerializer
from application.licenses.services.export_license_components import (
    export_license_components_csv,
    export_license_components_excel,
)
from application.licenses.services.license_component import (
    license_components_bulk_delete,
)
from application.notifications.services.send_notifications_product_member import (
    send_invitation_notification,
)
from application.rules.services.evaluator import apply_all_rules_for_product

logger = logging.getLogger("secobserve.core")


class ProductDeletionActionsMixin:
    def _get_product(self, request: Request, kwargs: dict[str, Any]) -> Product:
        viewset = cast(ModelViewSet, self)
        lookup_url_kwarg = viewset.lookup_url_kwarg or viewset.lookup_field
        assert lookup_url_kwarg in kwargs

        # Bypass filter backends because `name` is both a Product list filter and
        # the delete confirmation parameter. The base queryset remains user-scoped,
        # and object permissions are still enforced explicitly.
        product = get_object_or_404(
            viewset.get_queryset(),
            **{viewset.lookup_field: kwargs[lookup_url_kwarg]},
        )
        viewset.check_object_permissions(request, product)
        return cast(Product, product)

    @extend_schema(
        request=None,
        parameters=[
            OpenApiParameter(
                name="name",
                type=str,
                location=OpenApiParameter.QUERY,
                required=True,
                description="Exact, case- and whitespace-sensitive Product or Product Group name.",
            )
        ],
        responses={
            HTTP_204_NO_CONTENT: None,
            HTTP_400_BAD_REQUEST: OpenApiResponse(description="Invalid or non-matching confirmation name."),
            HTTP_403_FORBIDDEN: OpenApiResponse(description="Product delete permission is required."),
            HTTP_409_CONFLICT: OpenApiResponse(description="Deletion is blocked by a restricted reference."),
        },
    )
    def destroy(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        product = self._get_product(request, kwargs)
        confirmation_names = request.query_params.getlist("name")
        if confirmation_names != [product.name]:
            raise ValidationError({"name": "Confirmation name must match the product name."})

        product.delete()
        return Response(status=HTTP_204_NO_CONTENT)


class ProductCountAnnotationsMixin(ModelViewSet):
    is_product_group: bool

    def _populate_count_annotations(self, products: list[Product]) -> None:
        if not products:
            return

        settings = Settings.load()
        populate_product_count_annotations(
            products,
            is_product_group=self.is_product_group,
            use_metrics=settings.observation_count_from_metrics,
            include_license_counts=settings.feature_license_management,
        )
        if self.is_product_group:
            populate_product_group_product_counts(products)

    def list(self, request: Request, *args: Any, **kwargs: Any) -> Response:  # pylint: disable=unused-argument
        queryset = self.filter_queryset(self.get_queryset())

        page = self.paginate_queryset(queryset)
        if page is not None:
            products = list(page)
            self._populate_count_annotations(products)
            serializer = self.get_serializer(products, many=True)
            return self.get_paginated_response(serializer.data)

        products = list(queryset)
        self._populate_count_annotations(products)
        serializer = self.get_serializer(products, many=True)
        return Response(serializer.data)

    def retrieve(self, request: Request, *args: Any, **kwargs: Any) -> Response:  # pylint: disable=unused-argument
        product = self.get_object()
        self._populate_count_annotations([product])
        serializer = self.get_serializer(product)
        return Response(serializer.data)

    def update(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        partial = kwargs.pop("partial", False)
        product = self.get_object()
        serializer = self.get_serializer(product, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)

        prefetched_objects_cache = getattr(product, "_prefetched_objects_cache", None)
        if prefetched_objects_cache:
            prefetched_objects_cache.clear()

        updated_product = serializer.instance
        if updated_product:
            self._populate_count_annotations([updated_product])
            response_serializer = self.get_serializer(updated_product)
            return Response(response_serializer.data)

        return Response()


class ProductGroupViewSet(ProductCountAnnotationsMixin, ProductDeletionActionsMixin, ModelViewSet):
    serializer_class = ProductGroupSerializer
    filterset_class = ProductGroupFilter
    permission_classes = (IsAuthenticated, UserHasProductGroupPermission)
    queryset = Product.objects.none()
    filter_backends = [SearchFilter, DjangoFilterBackend]
    search_fields = ["name"]
    is_product_group = True

    def get_serializer_class(self) -> type[BaseSerializer[Any]]:
        if self.action == "list":
            return ProductGroupListSerializer

        return super().get_serializer_class()

    def get_queryset(self) -> QuerySet[Product]:
        return get_products(is_product_group=True)


class ProductGroupNameViewSet(GenericViewSet, ListModelMixin, RetrieveModelMixin):
    serializer_class = ProductNameSerializer
    filterset_class = ProductGroupFilter
    permission_classes = (IsAuthenticated, UserHasProductGroupPermission)
    queryset = Product.objects.none()
    filter_backends = [SearchFilter, DjangoFilterBackend]
    search_fields = ["name"]

    def get_queryset(self) -> QuerySet[Product]:
        return get_products(is_product_group=True)


class ProductViewSet(ProductCountAnnotationsMixin, ProductDeletionActionsMixin, ModelViewSet):
    serializer_class = ProductSerializer
    filterset_class = ProductFilter
    permission_classes = (IsAuthenticated, UserHasProductPermission)
    queryset = Product.objects.none()
    filter_backends = [SearchFilter, DjangoFilterBackend]
    search_fields = ["name"]
    is_product_group = False

    def get_queryset(self) -> QuerySet[Product]:
        return (
            get_products(is_product_group=False)
            .select_related("product_group")
            .select_related("product_group__license_policy")
            .select_related("repository_default_branch")
        )

    def get_serializer_class(self) -> type[BaseSerializer[Any]]:
        if self.action == "list":
            return ProductListSerializer

        return super().get_serializer_class()

    @extend_schema(
        methods=["GET"],
        responses={200: None},
        parameters=[
            OpenApiParameter(name="status", description="status", type=str),
        ],
    )
    @action(detail=True, methods=["get"])
    def export_observations_excel(self, request: Request, pk: int) -> FileResponse:
        product = self.__get_product(pk)

        statuses = self.request.query_params.getlist("status")
        for status in statuses:
            if status and (status, status) not in Status.STATUS_CHOICES:
                raise ValidationError(f"Status {status} is not a valid choice")

        return excel_response(export_observations_excel_for_product(product, statuses), "observations.xlsx")

    @extend_schema(
        methods=["GET"],
        responses={200: None},
        parameters=[
            OpenApiParameter(name="status", description="status", type=str),
        ],
    )
    @action(detail=True, methods=["get"])
    def export_observations_csv(self, request: Request, pk: int) -> FileResponse:
        product = self.__get_product(pk)

        statuses = self.request.query_params.getlist("status")
        for status in statuses:
            if status and (status, status) not in Status.STATUS_CHOICES:
                raise ValidationError(f"Status {status} is not a valid choice")

        return export_observations_csv_for_product(product, statuses)

    @action(detail=True, methods=["get"])
    def export_license_components_excel(self, request: Request, pk: int) -> FileResponse:
        product = self.__get_product(pk)
        return excel_response(export_license_components_excel(product), "license_components.xlsx")

    @extend_schema(
        methods=["GET"],
        responses={200: None},
    )
    @action(detail=True, methods=["get"])
    def export_license_components_csv(self, request: Request, pk: int) -> FileResponse:
        product = self.__get_product(pk)
        return export_license_components_csv(product)

    @extend_schema(
        methods=["POST"],
        request=None,
        responses={HTTP_204_NO_CONTENT: None},
    )
    @action(detail=True, methods=["post"])
    def apply_rules(self, request: Request, pk: int) -> Response:
        product = self.__get_product(pk)
        user_has_permission_or_403(product, Permissions.Product_Rule_Apply)

        apply_all_rules_for_product(product)

        return Response(status=HTTP_204_NO_CONTENT)

    @extend_schema(
        methods=["GET"],
        responses={HTTP_200_OK: SecurityGateCountSerializer(many=True)},
    )
    @action(detail=True, methods=["get"])
    def security_gate_counts(self, request: Request, pk: int) -> Response:
        product = self.__get_product(pk)
        return Response(SecurityGateCountSerializer(explain_security_gate(product), many=True).data)

    @extend_schema(
        methods=["POST"],
        request=ObservationBulkAssessmentSerializer,
        responses={HTTP_204_NO_CONTENT: None},
    )
    @action(detail=True, methods=["post"])
    def observations_bulk_assessment(self, request: Request, pk: int) -> Response:
        product = self.__get_product(pk)
        user_has_permission_or_403(product, Permissions.Observation_Assessment)

        request_serializer = ObservationBulkAssessmentSerializer(data=request.data)
        if not request_serializer.is_valid():
            raise ValidationError(request_serializer.errors)

        observations_bulk_assessment(
            product=product,
            new_severity=request_serializer.validated_data.get("severity"),
            new_status=request_serializer.validated_data.get("status"),
            new_priority=request_serializer.validated_data.get("priority"),
            new_priority_changed="priority" in request_serializer.validated_data,
            comment=request_serializer.validated_data.get("comment"),
            observation_ids=request_serializer.validated_data.get("observations"),
            new_vex_justification=request_serializer.validated_data.get("vex_justification"),
            new_vex_remediations=request_serializer.validated_data.get("vex_remediations"),
            new_risk_acceptance_expiry_date=request_serializer.validated_data.get("risk_acceptance_expiry_date"),
        )
        return Response(status=HTTP_204_NO_CONTENT)

    @extend_schema(
        methods=["POST"],
        request=ObservationBulkMarkDuplicatesSerializer,
        responses={HTTP_204_NO_CONTENT: None},
    )
    @action(detail=True, methods=["post"])
    def observations_bulk_mark_duplicates(self, request: Request, pk: int) -> Response:
        product = self.__get_product(pk)
        user_has_permission_or_403(product, Permissions.Observation_Assessment)

        request_serializer = ObservationBulkMarkDuplicatesSerializer(data=request.data)
        if not request_serializer.is_valid():
            raise ValidationError(request_serializer.errors)

        observations_bulk_mark_duplicates(
            product,
            request_serializer.validated_data.get("observation_id"),
            request_serializer.validated_data.get("potential_duplicates"),
        )
        return Response(status=HTTP_204_NO_CONTENT)

    @extend_schema(
        methods=["POST"],
        request=ObservationBulkDeleteSerializer,
        responses={HTTP_204_NO_CONTENT: None},
    )
    @action(detail=True, methods=["post"])
    def observations_bulk_delete(self, request: Request, pk: int) -> Response:
        product = self.__get_product(pk)
        user_has_permission_or_403(product, Permissions.Observation_Delete)

        request_serializer = ObservationBulkDeleteSerializer(data=request.data)
        if not request_serializer.is_valid():
            raise ValidationError(request_serializer.errors)

        observations_bulk_delete(product, request_serializer.validated_data.get("observations"))
        return Response(status=HTTP_204_NO_CONTENT)

    @extend_schema(
        methods=["POST"],
        request=LicenseComponentBulkDeleteSerializer,
        responses={HTTP_204_NO_CONTENT: None},
    )
    @action(detail=True, methods=["post"])
    def license_components_bulk_delete(self, request: Request, pk: int) -> Response:
        product = self.__get_product(pk)
        user_has_permission_or_403(product, Permissions.License_Component_Delete)

        request_serializer = LicenseComponentBulkDeleteSerializer(data=request.data)
        if not request_serializer.is_valid():
            raise ValidationError(request_serializer.errors)

        license_components_bulk_delete(product, request_serializer.validated_data.get("components"))
        return Response(status=HTTP_204_NO_CONTENT)

    @extend_schema(
        methods=["POST"],
        request=CryptoAssetBulkDeleteSerializer,
        responses={HTTP_204_NO_CONTENT: None},
    )
    @action(detail=True, methods=["post"])
    def crypto_assets_bulk_delete(self, request: Request, pk: int) -> Response:
        product = self.__get_product(pk)
        user_has_permission_or_403(product, Permissions.Crypto_Asset_Delete)

        request_serializer = CryptoAssetBulkDeleteSerializer(data=request.data)
        if not request_serializer.is_valid():
            raise ValidationError(request_serializer.errors)

        crypto_assets_bulk_delete(product, request_serializer.validated_data.get("crypto_assets"))
        return Response(status=HTTP_204_NO_CONTENT)

    @extend_schema(
        methods=["POST"],
        request=None,
        responses={HTTP_204_NO_CONTENT: None},
    )
    @action(detail=True, methods=["post"])
    def synchronize_issues(self, request: Request, pk: int) -> Response:
        product = self.__get_product(pk)
        user_has_permission_or_403(product, Permissions.Product_Edit)

        observations = Observation.objects.filter(product=product)
        push_observations_to_issue_tracker(product, set(observations))

        return Response(status=HTTP_204_NO_CONTENT)

    def __get_product(self, pk: int) -> Product:
        if not pk:
            raise ValidationError("No id provided")

        product = get_product_by_id(pk)
        if not product:
            raise NotFound()

        user_has_permission_or_403(product, Permissions.Product_View)

        return product


class ProductNameViewSet(GenericViewSet, ListModelMixin, RetrieveModelMixin):
    serializer_class = ProductNameSerializer
    filterset_class = ProductFilter
    permission_classes = (IsAuthenticated, UserHasProductPermission)
    queryset = Product.objects.none()
    filter_backends = [SearchFilter, DjangoFilterBackend]
    search_fields = ["name"]

    def get_queryset(self) -> QuerySet[Product]:
        return get_products(is_product_group=False)


class ProductMemberViewSet(ModelViewSet):
    serializer_class = ProductMemberSerializer
    filterset_class = ProductMemberFilter
    permission_classes = (IsAuthenticated, UserHasProductMemberPermission)
    queryset = Product_Member.objects.none()
    filter_backends = [DjangoFilterBackend]

    def get_queryset(self) -> QuerySet[Product_Member]:
        return get_product_members().select_related("product").select_related("user")


class ProductAuthorizationGroupMemberViewSet(ModelViewSet):
    serializer_class = ProductAuthorizationGroupMemberSerializer
    filterset_class = ProductAuthorizationGroupMemberFilter
    permission_classes = (
        IsAuthenticated,
        UserHasProductAuthorizationGroupMemberPermission,
    )
    queryset = Product_Authorization_Group_Member.objects.none()
    filter_backends = [DjangoFilterBackend]

    def get_queryset(self) -> QuerySet[Product_Authorization_Group_Member]:
        return get_product_authorization_group_members().select_related("product").select_related("authorization_group")


# No update and no delete: resend and revoke are the only changes of an invitation
class ProductInvitationViewSet(GenericViewSet, CreateModelMixin, ListModelMixin, RetrieveModelMixin):
    serializer_class = ProductInvitationSerializer
    filterset_class = ProductInvitationFilter
    permission_classes = (IsAuthenticated, UserHasProductInvitationPermission)
    queryset = Product_Invitation.objects.none()
    filter_backends = [DjangoFilterBackend]

    def get_queryset(self) -> QuerySet[Product_Invitation]:
        return get_product_invitations().select_related("product").select_related("invited_by")

    @extend_schema(
        methods=["PATCH"],
        request=None,
        responses={HTTP_204_NO_CONTENT: None},
    )
    @action(detail=True, methods=["patch"])
    def resend(self, request: Request, pk: int) -> Response:  # pylint: disable=unused-argument
        invitation = self.get_object()
        if invitation.status != Product_Invitation_Status.INVITATION_STATUS_PENDING:
            raise ValidationError("Only pending invitations can be resent")
        if invitation.expires_at < timezone.now():
            raise ValidationError("The invitation has expired, invite the user again")

        send_invitation_notification(invitation)

        return Response(status=HTTP_204_NO_CONTENT)

    @extend_schema(
        methods=["PATCH"],
        request=None,
        responses={HTTP_204_NO_CONTENT: None},
    )
    @action(detail=True, methods=["patch"])
    def revoke(self, request: Request, pk: int) -> Response:  # pylint: disable=unused-argument
        invitation = self.get_object()
        if invitation.status != Product_Invitation_Status.INVITATION_STATUS_PENDING:
            raise ValidationError("Only pending invitations can be revoked")

        invitation.status = Product_Invitation_Status.INVITATION_STATUS_REVOKED
        invitation.save()

        return Response(status=HTTP_204_NO_CONTENT)


class BranchViewSet(ModelViewSet):
    serializer_class = BranchSerializer
    filterset_class = BranchFilter
    permission_classes = (IsAuthenticated, UserHasBranchPermission)
    queryset = Branch.objects.none()
    filter_backends = [SearchFilter, DjangoFilterBackend]
    search_fields = ["name"]

    def get_queryset(self) -> QuerySet[Branch]:
        # The product group is needed to determine the thresholds of the security gate
        return get_branches(with_annotations=True).select_related("product", "product__product_group")

    def destroy(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        instance: Branch = self.get_object()
        if instance.is_default_branch:
            raise ValidationError("You cannot delete the default branch of a product.")

        return super().destroy(request, *args, **kwargs)


class BranchNameViewSet(GenericViewSet, ListModelMixin, RetrieveModelMixin):
    serializer_class = BranchNameSerializer
    filterset_class = BranchFilter
    permission_classes = (IsAuthenticated, UserHasBranchPermission)
    queryset = Branch.objects.none()
    filter_backends = [SearchFilter, DjangoFilterBackend]
    search_fields = ["name"]

    def get_queryset(self) -> QuerySet[Branch]:
        return get_branches().select_related("product")


class ServiceViewSet(ModelViewSet):
    serializer_class = ServiceSerializer
    filterset_class = ServiceFilter
    permission_classes = (IsAuthenticated, UserHasServicePermission)
    queryset = Service.objects.none()
    filter_backends = [SearchFilter, DjangoFilterBackend]
    search_fields = ["name"]

    def get_queryset(self) -> QuerySet[Service]:
        return get_services(with_annotations=True).select_related("product")


class ServiceNameViewSet(GenericViewSet, ListModelMixin, RetrieveModelMixin):
    serializer_class = ServiceNameSerializer
    filterset_class = ServiceFilter
    permission_classes = (IsAuthenticated, UserHasServicePermission)
    queryset = Service.objects.none()
    filter_backends = [SearchFilter, DjangoFilterBackend]
    search_fields = ["name"]

    def get_queryset(self) -> QuerySet[Service]:
        return get_services().select_related("product")


class ProductApiTokenViewset(ViewSet):
    serializer_class = ProductApiTokenSerializer

    @extend_schema(
        parameters=[
            OpenApiParameter(name="product", location=OpenApiParameter.QUERY, required=True, type=int),
            OpenApiParameter(
                name="ordering",
                location=OpenApiParameter.QUERY,
                description="role, name, expiration_date, created or last_used, descending with a leading -",
                type=str,
            ),
        ],
    )
    def list(self, request: Request) -> Response:
        product_id = str(request.query_params.get("product", ""))
        if not product_id:
            raise ValidationError("Product is required")
        if not product_id.isdigit():
            raise ValidationError("Product id must be an integer")
        product = _get_product(int(str(product_id)))
        user_has_permission_or_403(product, Permissions.Product_View)
        tokens = get_product_api_tokens(product, request.query_params.get("ordering", ""))
        serializer = ProductApiTokenSerializer(tokens, many=True)
        response_data = {"results": serializer.data}
        return Response(response_data)

    @extend_schema(
        request=ProductApiTokenSerializer,
        responses={HTTP_200_OK: ApiTokenCreateResponseSerializer},
    )
    def create(self, request: Request) -> Response:
        request_serializer = ProductApiTokenSerializer(data=request.data)
        if not request_serializer.is_valid():
            raise ValidationError(request_serializer.errors)

        product = _get_product(request_serializer.validated_data.get("product"))

        user_has_permission_or_403(product, Permissions.Product_Api_Token_Create)

        token = create_product_api_token(
            product,
            request_serializer.validated_data.get("role"),
            request_serializer.validated_data.get("name"),
            request_serializer.validated_data.get("expiration_date"),
        )

        response = Response({"token": token}, status=HTTP_201_CREATED)
        logger.info(format_log_message(message="Product API token created", response=response))
        return response

    @extend_schema(
        parameters=[
            OpenApiParameter(name="id", location=OpenApiParameter.PATH, required=True, type=int),
        ],
        responses={HTTP_204_NO_CONTENT: None},
    )
    def destroy(self, request: Request, pk: int) -> Response:
        API_TOKEN_NOT_VALID = "API token not valid"

        api_token = get_api_token_by_id(pk)
        if not api_token:
            raise ValidationError(API_TOKEN_NOT_VALID)

        product_id = get_product_id_from_api_token_user_name(api_token.user.username)
        if not product_id:
            raise ValidationError(API_TOKEN_NOT_VALID)

        product = get_product_by_id(product_id)
        if not product or not get_product_member(product, api_token.user):
            raise ValidationError(API_TOKEN_NOT_VALID)

        user_has_permission_or_403(product, Permissions.Product_Api_Token_Revoke)

        revoke_product_api_token(product, api_token)

        response = Response(status=HTTP_204_NO_CONTENT)
        logger.info(format_log_message(message="Product API token revoked", response=response))
        return response


def _get_product(product_id: int) -> Product:
    product = get_product_by_id(product_id)
    if not product:
        raise ValidationError(f"Product {product_id} does not exist")
    return product
