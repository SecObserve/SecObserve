from typing import Any, Optional

from django.db.models import Exists, OuterRef, Q, QuerySet
from django_filters import (
    BooleanFilter,
    CharFilter,
    FilterSet,
    NumberFilter,
    OrderingFilter,
)
from rest_framework.request import Request

from application.access_control.models import (
    API_Token_Multiple,
    Authorization_Group,
    Authorization_Group_Member,
    Instance_Permission,
    User,
)
from application.authorization.services.roles_permissions import Roles
from application.core.models import (
    Product,
    Product_Authorization_Group_Member,
    Product_Member,
)


def _get_product_and_group_ids(product_id: int) -> list[int]:
    product = Product.objects.filter(id=product_id).select_related("product_group").first()
    if product is None:
        return []

    product_ids = [product.id]
    if product.product_group_id:
        product_ids.append(product.product_group_id)
    return product_ids


class UserFilter(FilterSet):
    username = CharFilter(field_name="username", lookup_expr="icontains")
    full_name = CharFilter(field_name="full_name", lookup_expr="icontains")
    authorization_group = NumberFilter(field_name="authorization_groups")
    exclude_authorization_group = NumberFilter(
        field_name="exclude_authorization_group",
        method="get_exclude_authorization_group",
    )
    exclude_license_group = NumberFilter(field_name="exclude_license_group", method="get_exclude_license_group")
    exclude_license_policy = NumberFilter(field_name="exclude_license_policy", method="get_exclude_license_policy")
    exclude_product = NumberFilter(field_name="exclude_product", method="get_exclude_product")
    member_of_product = NumberFilter(field_name="member_of_product", method="get_member_of_product")
    assessment_approver_for_product = NumberFilter(
        field_name="assessment_approver_for_product", method="get_assessment_approver_for_product"
    )
    # Annotated by get_users_without_api_tokens for superusers
    has_instance_permissions = BooleanFilter(field_name="has_instance_permissions")

    def get_member_of_product(
        self,
        queryset: QuerySet,
        name: Any,  # pylint: disable=unused-argument
        value: Any,
    ) -> QuerySet:
        # Users who are members of the product - directly or via an authorization group - including
        # membership inherited from the product's product group. The "authorization_groups" relation
        # is traversed twice: User -> authorization groups -> products the group is assigned to.
        if value is not None:
            return queryset.filter(
                Q(product_members__id=value)  # direct member of the product
                | Q(product_members__products__id=value)  # direct member of the product group
                | Q(authorization_groups__authorization_groups__id=value)  # via an authorization group of the product
                | Q(authorization_groups__authorization_groups__products__id=value)  # via an auth group of the group
            ).distinct()
        return queryset

    def get_assessment_approver_for_product(
        self,
        queryset: QuerySet,
        name: Any,  # pylint: disable=unused-argument
        value: Any,
    ) -> QuerySet:
        product_ids = _get_product_and_group_ids(value)
        if not product_ids:
            return queryset.none()

        product_members = Product_Member.objects.filter(
            product_id__in=product_ids,
            user=OuterRef("pk"),
            role__gte=Roles.Writer,
        )
        product_authorization_group_members = Product_Authorization_Group_Member.objects.filter(
            product_id__in=product_ids,
            authorization_group__users=OuterRef("pk"),
            role__gte=Roles.Writer,
        )
        return (
            queryset.annotate(
                assessment_approver_product_member=Exists(product_members),
                assessment_approver_group_member=Exists(product_authorization_group_members),
            )
            .filter(Q(assessment_approver_product_member=True) | Q(assessment_approver_group_member=True))
            .distinct()
        )

    def get_exclude_authorization_group(
        self,
        queryset: QuerySet,
        name: Any,  # pylint: disable=unused-argument
        value: Any,
    ) -> QuerySet:
        if value is not None:
            return queryset.exclude(authorization_groups__id=value)
        return queryset

    def get_exclude_license_group(
        self,
        queryset: QuerySet,
        name: Any,  # pylint: disable=unused-argument
        value: Any,
    ) -> QuerySet:
        if value is not None:
            return queryset.exclude(license_groups__id=value)
        return queryset

    def get_exclude_license_policy(
        self,
        queryset: QuerySet,
        name: Any,  # pylint: disable=unused-argument
        value: Any,
    ) -> QuerySet:
        if value is not None:
            return queryset.exclude(license_policies__id=value)
        return queryset

    def get_exclude_product(
        self,
        queryset: QuerySet,
        name: Any,  # pylint: disable=unused-argument
        value: Any,
    ) -> QuerySet:
        if value is not None:
            return queryset.exclude(product_members__id=value)
        return queryset

    ordering = OrderingFilter(
        # tuple-mapping retains order
        fields=(
            ("username", "username"),
            ("full_name", "full_name"),
            ("is_oidc_user", "is_oidc_user"),
            ("is_active", "is_active"),
            ("is_superuser", "is_superuser"),
            ("is_external", "is_external"),
            ("is_service_account", "is_service_account"),
            ("has_instance_permissions", "has_instance_permissions"),
        ),
    )

    class Meta:
        model = User
        fields = [
            "username",
            "full_name",
            "is_oidc_user",
            "is_active",
            "is_superuser",
            "is_external",
            "is_service_account",
        ]

    def __init__(
        self,
        data: Optional[Any] = None,
        queryset: Optional[QuerySet] = None,
        *,
        request: Optional[Request] = None,
        prefix: Optional[Any] = None,
    ):
        super().__init__(data, queryset, request=request, prefix=prefix)
        if request and not request.user.is_superuser:
            self.filters.pop("is_oidc_user")
            self.filters.pop("is_active")
            self.filters.pop("is_superuser")
            self.filters.pop("is_external")
            self.filters.pop("is_service_account")
            self.filters.pop("has_instance_permissions")
            self.filters["ordering"] = OrderingFilter(
                fields=(
                    ("username", "username"),
                    ("full_name", "full_name"),
                ),
            )


class AuthorizationGroupFilter(FilterSet):
    name = CharFilter(field_name="name", lookup_expr="icontains")
    oidc_group = CharFilter(field_name="oidc_group", lookup_expr="icontains")
    user = NumberFilter(field_name="users")
    exclude_license_group = NumberFilter(field_name="exclude_license_group", method="get_exclude_license_group")
    exclude_license_policy = NumberFilter(field_name="exclude_license_policy", method="get_exclude_license_policy")
    exclude_product = NumberFilter(field_name="exclude_product", method="get_exclude_product")
    member_of_product = NumberFilter(field_name="member_of_product", method="get_member_of_product")
    assessment_approver_for_product = NumberFilter(
        field_name="assessment_approver_for_product", method="get_assessment_approver_for_product"
    )

    def get_member_of_product(
        self,
        queryset: QuerySet,
        name: Any,  # pylint: disable=unused-argument
        value: Any,
    ) -> QuerySet:
        # Authorization groups assigned to the product, including those inherited from its product group.
        if value is not None:
            return queryset.filter(
                Q(authorization_groups__id=value)  # assigned to the product
                | Q(authorization_groups__products__id=value)  # assigned to the product's product group
            ).distinct()
        return queryset

    def get_assessment_approver_for_product(
        self,
        queryset: QuerySet,
        name: Any,  # pylint: disable=unused-argument
        value: Any,
    ) -> QuerySet:
        product_ids = _get_product_and_group_ids(value)
        if not product_ids:
            return queryset.none()

        product_authorization_group_members = Product_Authorization_Group_Member.objects.filter(
            product_id__in=product_ids,
            authorization_group=OuterRef("pk"),
            role__gte=Roles.Writer,
        )
        return queryset.annotate(
            assessment_approver_product_authorization_group=Exists(product_authorization_group_members),
        ).filter(assessment_approver_product_authorization_group=True)

    def get_exclude_license_group(
        self,
        queryset: QuerySet,
        name: Any,  # pylint: disable=unused-argument
        value: Any,
    ) -> QuerySet:
        if value is not None:
            return queryset.exclude(license_groups__id=value)
        return queryset

    def get_exclude_license_policy(
        self,
        queryset: QuerySet,
        name: Any,  # pylint: disable=unused-argument
        value: Any,
    ) -> QuerySet:
        if value is not None:
            return queryset.exclude(license_policies__id=value)
        return queryset

    def get_exclude_product(
        self,
        queryset: QuerySet,
        name: Any,  # pylint: disable=unused-argument
        value: Any,
    ) -> QuerySet:
        if value is not None:
            return queryset.exclude(authorization_groups__id=value)
        return queryset

    ordering = OrderingFilter(
        # tuple-mapping retains order
        fields=(("name", "name"), ("oidc_group", "oidc_group")),
    )

    class Meta:
        model = Authorization_Group
        fields = ["name", "oidc_group"]

    def get_user(
        self,
        queryset: QuerySet,
        name: Any,  # pylint: disable=unused-argument
        value: Any,
    ) -> QuerySet:
        # field_name is used as a positional argument

        authorization_group_members = Authorization_Group_Member.objects.filter(user__id=value)
        queryset = queryset.annotate(
            member=Exists(authorization_group_members),
        )
        return queryset.filter(member=True)


class AuthorizationGroupMemberFilter(FilterSet):
    username = CharFilter(field_name="user__username", lookup_expr="icontains")
    full_name = CharFilter(field_name="user__full_name", lookup_expr="icontains")

    ordering = OrderingFilter(
        # tuple-mapping retains order
        fields=(
            ("user__full_name", "user_data.full_name"),
            ("authorization_group", "authorization_group"),
            ("user", "user"),
            ("is_manager", "is_manager"),
        ),
    )

    class Meta:
        model = Authorization_Group_Member
        fields = ["authorization_group", "user", "is_manager", "username", "full_name"]


class InstancePermissionFilter(FilterSet):
    ordering = OrderingFilter(
        # tuple-mapping retains order
        fields=(
            ("area", "area"),
            ("role", "role"),
        ),
    )

    class Meta:
        model = Instance_Permission
        fields = ["user", "authorization_group", "area", "role"]


class ApiTokenFilter(FilterSet):
    username = CharFilter(field_name="user__username", lookup_expr="icontains")

    ordering = OrderingFilter(
        # tuple-mapping retains order
        fields=(
            ("user__username", "username"),
            ("user", "user"),
            ("name", "name"),
            ("expiration_date", "expiration_date"),
            ("created", "created"),
            ("last_used", "last_used"),
        )
    )

    class Meta:
        model = API_Token_Multiple
        fields = ["username", "user"]
