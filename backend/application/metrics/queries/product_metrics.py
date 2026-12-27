from typing import Optional

from django.db.models.query import QuerySet

from application.access_control.services.current_user import get_current_user
from application.core.models import (
    Product,
)
from application.core.queries.product import get_latest_metrics_pks, get_product_ids
from application.metrics.models import Product_Metrics


def get_product_metrics() -> QuerySet[Product_Metrics]:
    user = get_current_user()

    if user is None:
        return Product_Metrics.objects.none()

    product_metrics = Product_Metrics.objects.all().order_by("id")

    if not user.can_access_all_products:
        product_ids = get_product_ids(is_product_group=False)
        product_metrics = product_metrics.filter(product_id__in=product_ids)

    return product_metrics


def get_latest_product_metrics(product: Optional[Product]) -> QuerySet[Product_Metrics]:
    products = Product.objects.filter(is_product_group=False)
    if product:
        if product.is_product_group:
            products = products.filter(product_group=product)
        else:
            products = products.filter(pk=product.pk)

    return get_product_metrics().filter(pk__in=get_latest_metrics_pks(Product_Metrics, products))
