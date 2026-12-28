from typing import Optional

from django.db.models.query import QuerySet

from application.access_control.services.current_user import get_current_user
from application.core.queries.product import get_product_ids
from application.licenses.models import Concluded_License


def get_concluded_license(concluded_license_id: int) -> Optional[Concluded_License]:
    try:
        return Concluded_License.objects.get(id=concluded_license_id)
    except Concluded_License.DoesNotExist:
        return None


def get_concluded_licenses() -> QuerySet[Concluded_License]:
    user = get_current_user()

    if user is None:
        return Concluded_License.objects.none()

    components = Concluded_License.objects.all().order_by("id")

    if not user.can_access_all_products:
        product_ids = get_product_ids()
        components = components.filter(product_id__in=product_ids)

    return components
