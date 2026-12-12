from django.db.models.query import QuerySet

from application.access_control.services.current_user import get_current_user
from application.core.models import Product_Invitation
from application.core.queries.product import get_products


def get_product_invitations() -> QuerySet[Product_Invitation]:
    user = get_current_user()

    if user is None:
        return Product_Invitation.objects.none()

    product_invitations = Product_Invitation.objects.all().order_by("id")

    if user.can_access_all_products:
        return product_invitations

    products = get_products()
    return product_invitations.filter(product__in=products)
