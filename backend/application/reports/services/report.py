from dataclasses import dataclass
from typing import Any, Callable

from django.core.exceptions import SuspiciousFileOperation
from django.db.models import Max, Q
from django.db.models.query import QuerySet
from django.http import FileResponse, QueryDict
from django.utils.http import content_disposition_header
from django.utils.text import get_valid_filename
from django_filters import FilterSet
from rest_framework.exceptions import ValidationError

from application.access_control.models import Authorization_Group, User
from application.access_control.queries.authorization_group import (
    get_authorization_groups,
)
from application.access_control.queries.user import get_users_without_api_tokens
from application.access_control.services.current_user import get_current_user
from application.authorization.services.authorization import (
    role_has_permission,
    user_has_permission,
)
from application.authorization.services.roles_permissions import Permissions
from application.commons.services.export import ExportColumn, excel_response
from application.core.api.filters import ObservationFilter
from application.core.models import Product, Product_Authorization_Group_Member
from application.core.queries.branch import get_branches
from application.core.queries.observation import get_observations
from application.core.queries.product import get_products
from application.core.queries.service import get_services
from application.core.services import export_observations
from application.crypto_assets.api.filters import CryptoAssetFilter
from application.crypto_assets.queries.crypto_asset import get_crypto_assets
from application.crypto_assets.services import export_crypto_assets
from application.licenses.api.filters import LicenseComponentFilter
from application.licenses.queries.license_component import get_license_components
from application.licenses.services import export_license_components
from application.reports.models import Report
from application.reports.types import Report_Entity, Report_Format


@dataclass(frozen=True)
class _Entity:
    # Queryset with the authorization of the current user
    queryset: Callable[[], QuerySet]
    filterset: type[FilterSet]
    columns: list[ExportColumn]
    export_excel: Callable[[QuerySet, list[str]], Any]
    export_csv: Callable[[QuerySet, list[str]], FileResponse]


_ENTITIES = {
    Report_Entity.ENTITY_OBSERVATIONS: _Entity(
        get_observations,
        ObservationFilter,
        export_observations.COLUMNS,
        export_observations.export_observations_excel,
        export_observations.export_observations_csv,
    ),
    Report_Entity.ENTITY_LICENSE_COMPONENTS: _Entity(
        get_license_components,
        LicenseComponentFilter,
        export_license_components.COLUMNS,
        export_license_components.export_license_components_excel_queryset,
        export_license_components.export_license_components_csv_queryset,
    ),
    Report_Entity.ENTITY_CRYPTO_ASSETS: _Entity(
        get_crypto_assets,
        CryptoAssetFilter,
        export_crypto_assets.COLUMNS,
        export_crypto_assets.export_crypto_assets_excel,
        export_crypto_assets.export_crypto_assets_csv,
    ),
}


# Referenced objects the user may not see are rejected like ones that do not exist
_REFERENCES: dict[str, Callable[[], QuerySet]] = {
    "product": lambda: get_products(is_product_group=False),
    "product_group": lambda: get_products(is_product_group=True),
    "branch": get_branches,
    "origin_service": get_services,
}


def get_columns(entity: str) -> list[ExportColumn]:
    return _get_entity(entity).columns


def filter_queryset(entity: str, query: str) -> QuerySet:
    report_entity = _get_entity(entity)
    params = QueryDict(query)
    filterset = report_entity.filterset(params, queryset=report_entity.queryset())

    # Unknown parameters would be ignored by the filterset and the report would silently show too much
    unknown = sorted(set(params.keys()) - set(filterset.filters.keys()))
    if unknown:
        raise ValidationError({"query": f"Unknown filters: {', '.join(unknown)}"})
    for key, queryset in _REFERENCES.items():
        if key in filterset.filters:
            filterset.filters[key].queryset = queryset()
    if not filterset.is_valid():
        raise ValidationError({"query": filterset.errors})

    return filterset.qs


def run_report(report: Report) -> FileResponse:
    report_entity = _get_entity(report.entity)
    queryset = filter_queryset(report.entity, report.query)
    try:
        name = get_valid_filename(report.name)
    except SuspiciousFileOperation:
        # Raised when the name has no character that is allowed in a filename, e.g. "???"
        name = "report"

    if report.format == Report_Format.FORMAT_CSV:
        response = report_entity.export_csv(queryset, report.columns)
        response["Content-Disposition"] = content_disposition_header(True, f"{name}.csv")
        return response

    return excel_response(report_entity.export_excel(queryset, report.columns), f"{name}.xlsx")


def get_users_to_share(query: str, pks: list[int] | None = None) -> QuerySet[User]:
    users = get_users_without_api_tokens()
    if pks is not None:
        users = users.filter(pk__in=pks)
    current_user = get_current_user()
    if current_user:
        users = users.exclude(pk=current_user.pk)

    products = _get_referenced_products(query)
    if not products:
        return users

    # Prefilter in the database, the permission check itself would be too slow for all users
    product_ids = {product.pk for product in products} | {
        product.product_group_id for product in products if product.product_group_id
    }
    candidates = users.filter(
        Q(is_superuser=True)
        | Q(instance_role__isnull=False)
        | Q(product_members__in=product_ids)
        | Q(authorization_groups__authorization_groups__in=product_ids)
    ).distinct()
    allowed = [user.pk for user in candidates if all(_can_view(product, user) for product in products)]
    return users.filter(pk__in=allowed)


def get_authorization_groups_to_share(query: str, pks: list[int] | None = None) -> QuerySet[Authorization_Group]:
    authorization_groups = get_authorization_groups()
    if pks is not None:
        authorization_groups = authorization_groups.filter(pk__in=pks)
    products = _get_referenced_products(query)
    if not products:
        return authorization_groups

    allowed = [
        authorization_group.pk
        for authorization_group in authorization_groups.filter(
            product_authorization_group_member__isnull=False
        ).distinct()
        if all(_authorization_group_can_view(product, authorization_group) for product in products)
    ]
    return authorization_groups.filter(pk__in=allowed)


_SHARE_TARGETS: dict[str, tuple[str, Callable[[str, list[int]], QuerySet]]] = {
    "shared_with": ("users", get_users_to_share),
    "shared_with_authorization_groups": ("authorization groups", get_authorization_groups_to_share),
}


def check_shared_with(field: str, query: str, objects: list[User] | list[Authorization_Group]) -> None:
    if not objects:
        return
    label, get_allowed = _SHARE_TARGETS[field]
    pks = [obj.pk for obj in objects]
    allowed = set(get_allowed(query, pks).values_list("pk", flat=True))
    # IDs, not names: the names of users and groups the user cannot see must not leak
    not_allowed = sorted(pk for pk in pks if pk not in allowed)
    if not_allowed:
        raise ValidationError(
            {field: f"Report cannot be shared with {label} without permission: {', '.join(map(str, not_allowed))}"}
        )


def _get_referenced_products(query: str) -> list[Product]:
    params = QueryDict(query)
    products = []
    for key in ("product", "product_group"):
        value = params.get(key)
        if value is None:
            continue
        product = None
        if value.isdigit():
            product = _REFERENCES[key]().filter(pk=value).first()
        if not product:
            raise ValidationError({"query": f"{key} {value} not found"})
        products.append(product)
    return products


def _can_view(product: Product, user: User) -> bool:
    permission = Permissions.Product_Group_View if product.is_product_group else Permissions.Product_View
    return user_has_permission(product, permission, user)


def _authorization_group_can_view(product: Product, authorization_group: Authorization_Group) -> bool:
    # Like for users, the highest role of the product and its product group counts
    role = Product_Authorization_Group_Member.objects.filter(
        product_id__in=[pk for pk in (product.pk, product.product_group_id) if pk is not None],
        authorization_group=authorization_group,
    ).aggregate(Max("role", default=0))["role__max"]
    permission = Permissions.Product_Group_View if product.is_product_group else Permissions.Product_View
    return bool(role) and role_has_permission(role, permission)


def _get_entity(entity: str) -> _Entity:
    report_entity = _ENTITIES.get(entity)
    if not report_entity:
        raise ValidationError({"entity": f"Unknown entity: {entity}"})
    return report_entity
