from typing import Any

from rest_framework.exceptions import ValidationError
from rest_framework.request import Request

from application.authorization.services.authorization import (
    user_has_permission_or_403,
)
from application.authorization.services.roles_permissions import Permissions
from application.core.queries.product import get_product_by_id


def check_product_audit_trail_permission(request: Request, product_id: Any) -> None:
    # The permission depends on the role in the product, superusers also have access to the data of deleted products
    if request.user.is_superuser:
        return
    if not str(product_id).isdecimal():
        raise ValidationError("Product is required")
    product = get_product_by_id(int(product_id))
    if not product:
        raise ValidationError(f"Product {product_id} does not exist")
    user_has_permission_or_403(product, Permissions.Product_Audit_Trail_View)
