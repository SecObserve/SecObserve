from typing import Optional

from django.db.models import Count
from django.db.models.query import QuerySet

from application.access_control.services.current_user import get_current_user
from application.core.models import (
    Branch,
    Product,
)
from application.core.queries.product import get_products
from application.licenses.models import License_Component


def get_license_component(license_component_id: int) -> Optional[License_Component]:
    try:
        return License_Component.objects.get(id=license_component_id)
    except License_Component.DoesNotExist:
        return None


def get_license_components() -> QuerySet[License_Component]:
    user = get_current_user()

    if user is None:
        return License_Component.objects.none()

    components = License_Component.objects.all().order_by("id")

    if not user.can_access_all_products:
        product_ids = list(get_products().values_list("id", flat=True))
        components = components.filter(product_id__in=product_ids)

    return components


def get_license_component_licenses(
    product: Product, branch: Optional[Branch], order_by_1: str, order_by2: str, order_by_3: str
) -> QuerySet:
    license_components = get_license_components().filter(product=product)
    if branch:
        license_components = license_components.filter(branch=branch)

    license_components_overview = license_components.values(
        "branch__name",
        "effective_spdx_license__spdx_id",
        "effective_spdx_license__name",
        "effective_license_expression",
        "effective_non_spdx_license",
        "effective_multiple_licenses",
        "evaluation_result",
    ).annotate(Count("id"))

    if order_by_1:
        return license_components_overview.order_by(order_by_1, order_by2, order_by_3)

    return license_components_overview.order_by("numerical_evaluation_result", "effective_license_name", "branch__name")
