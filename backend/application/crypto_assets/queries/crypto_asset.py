from django.db.models import Exists, OuterRef, Q
from django.db.models.query import QuerySet

from application.access_control.services.current_user import get_current_user
from application.core.models import Product_Authorization_Group_Member, Product_Member
from application.crypto_assets.models import Crypto_Asset


def get_crypto_assets() -> QuerySet[Crypto_Asset]:
    user = get_current_user()

    if user is None:
        return Crypto_Asset.objects.none()

    crypto_assets = Crypto_Asset.objects.all().order_by("id")

    if not user.can_access_all_products:
        product_members = Product_Member.objects.filter(product=OuterRef("product_id"), user=user)
        product_group_members = Product_Member.objects.filter(product=OuterRef("product__product_group"), user=user)

        product_authorization_group_members = Product_Authorization_Group_Member.objects.filter(
            product=OuterRef("product_id"), authorization_group__users=user
        )

        product_group_authorization_group_members = Product_Authorization_Group_Member.objects.filter(
            product=OuterRef("product__product_group"), authorization_group__users=user
        )

        crypto_assets = crypto_assets.annotate(
            product__member=Exists(product_members),
            product__product_group__member=Exists(product_group_members),
            product__authorization_group_member=Exists(product_authorization_group_members),
            product__product_group_authorization_group_member=Exists(product_group_authorization_group_members),
        )

        crypto_assets = crypto_assets.filter(
            Q(product__member=True)
            | Q(product__product_group__member=True)
            | Q(product__authorization_group_member=True)
            | Q(product__product_group_authorization_group_member=True)
        )

    return crypto_assets
