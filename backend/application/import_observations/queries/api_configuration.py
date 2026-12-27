from typing import Optional

from django.db.models.query import QuerySet

from application.access_control.services.current_user import get_current_user
from application.core.models import (
    Product,
)
from application.core.queries.product import get_products
from application.import_observations.models import Api_Configuration


def get_api_configuration_by_id(
    api_configuration_id: int,
) -> Optional[Api_Configuration]:
    try:
        return Api_Configuration.objects.get(id=api_configuration_id)
    except Api_Configuration.DoesNotExist:
        return None


def get_api_configuration_by_name(product: Product, name: str) -> Optional[Api_Configuration]:
    try:
        return Api_Configuration.objects.get(product=product, name=name)
    except Api_Configuration.DoesNotExist:
        return None


def get_api_configurations() -> QuerySet[Api_Configuration]:
    user = get_current_user()

    if user is None:
        return Api_Configuration.objects.none()

    api_configurations = Api_Configuration.objects.all().order_by("id")

    if not user.can_access_all_products:
        product_ids = list(get_products().values_list("id", flat=True))
        api_configurations = api_configurations.filter(product_id__in=product_ids)

    return api_configurations
