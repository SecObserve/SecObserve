from django.db.models import Q
from django.db.models.query import QuerySet

from application.access_control.services.current_user import get_current_user
from application.authorization.services.roles_permissions import Roles
from application.core.models import (
    Product_Authorization_Group_Member,
    Product_Invitation,
    Product_Member,
)


def get_product_invitations() -> QuerySet[Product_Invitation]:
    user = get_current_user()

    if user is None:
        return Product_Invitation.objects.none()

    product_invitations = Product_Invitation.objects.all().order_by("id")

    # Only Maintainer and Owner can manage members, the invited email addresses are hidden from other roles
    if user.is_superuser or (user.instance_role or 0) >= Roles.Maintainer:
        return product_invitations

    member_products = Product_Member.objects.filter(user=user, role__gte=Roles.Maintainer).values("product")
    authorization_group_products = Product_Authorization_Group_Member.objects.filter(
        authorization_group__users=user, role__gte=Roles.Maintainer
    ).values("product")

    return product_invitations.filter(
        Q(product__in=member_products)
        | Q(product__product_group__in=member_products)
        | Q(product__in=authorization_group_products)
        | Q(product__product_group__in=authorization_group_products)
    )
