from django.db.models.query import QuerySet

from application.access_control.services.current_user import get_current_user
from application.core.queries.product import get_products
from application.crypto_assets.models import Crypto_Asset


def get_crypto_assets() -> QuerySet[Crypto_Asset]:
    user = get_current_user()

    if user is None:
        return Crypto_Asset.objects.none()

    crypto_assets = Crypto_Asset.objects.all().order_by("id")

    if not user.can_access_all_products:
        product_ids = list(get_products().values_list("id", flat=True))
        crypto_assets = crypto_assets.filter(product_id__in=product_ids)

    return crypto_assets
