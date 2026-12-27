from django.db.models.query import QuerySet

from application.access_control.services.current_user import get_current_user
from application.core.queries.product import get_products
from application.licenses.models import License_Component_Evidence


def get_license_component_evidences() -> QuerySet[License_Component_Evidence]:
    user = get_current_user()

    if user is None:
        return License_Component_Evidence.objects.none()

    components = License_Component_Evidence.objects.all().order_by("id")

    if not user.can_access_all_products:
        product_ids = list(get_products().values_list("id", flat=True))
        components = components.filter(license_component__product_id__in=product_ids)

    return components
