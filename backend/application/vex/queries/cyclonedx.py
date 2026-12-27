from typing import Optional

from django.db.models import Q
from django.db.models.query import QuerySet

from application.access_control.services.current_user import get_current_user
from application.core.queries.product import get_products
from application.vex.models import CycloneDX, CycloneDX_Branch, CycloneDX_Vulnerability


def get_cyclonedx_s() -> QuerySet[CycloneDX]:
    user = get_current_user()

    if user is None:
        return CycloneDX.objects.none()

    cyclonedx_s = CycloneDX.objects.all().order_by("id")

    if user.can_access_all_products and not user.is_superuser:
        cyclonedx_s = cyclonedx_s.filter(Q(product__isnull=False) | Q(user=user))
    elif not user.is_superuser:
        product_ids = list(get_products().values_list("id", flat=True))
        cyclonedx_s = cyclonedx_s.filter(Q(product_id__in=product_ids) | Q(product__isnull=True, user=user))

    return cyclonedx_s


def get_cyclonedx_by_document_id(document_id_prefix: str, document_base_id: str) -> Optional[CycloneDX]:
    user = get_current_user()

    if user is None:
        return None

    try:
        cyclonedx = CycloneDX.objects.get(
            document_id_prefix=document_id_prefix,
            document_base_id=document_base_id,
        )
        if not user.is_superuser and cyclonedx not in get_cyclonedx_s():
            return None
        return cyclonedx
    except CycloneDX.DoesNotExist:
        return None


def get_cyclonedx_vulnerabilities() -> QuerySet[CycloneDX_Vulnerability]:
    user = get_current_user()

    if user is None:
        return CycloneDX_Vulnerability.objects.none()

    if user.is_superuser:
        return CycloneDX_Vulnerability.objects.all().order_by("name")

    return CycloneDX_Vulnerability.objects.filter(cyclonedx__in=get_cyclonedx_s()).order_by("name")


def get_cyclonedx_branches() -> QuerySet[CycloneDX_Branch]:
    user = get_current_user()

    if user is None:
        return CycloneDX_Branch.objects.none()

    if user.is_superuser:
        return CycloneDX_Branch.objects.all().order_by("branch__name")

    return CycloneDX_Branch.objects.filter(cyclonedx__in=get_cyclonedx_s()).order_by("branch__name")
