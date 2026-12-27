from typing import Optional

from django.db.models import Q
from django.db.models.query import QuerySet

from application.access_control.services.current_user import get_current_user
from application.core.queries.product import get_products
from application.vex.models import OpenVEX, OpenVEX_Branch, OpenVEX_Vulnerability


def get_openvex_s() -> QuerySet[OpenVEX]:
    user = get_current_user()

    if user is None:
        return OpenVEX.objects.none()

    openvex_s = OpenVEX.objects.all().order_by("id")

    if user.can_access_all_products and not user.is_superuser:
        openvex_s = openvex_s.filter(Q(product__isnull=False) | Q(user=user))
    elif not user.is_superuser:
        product_ids = list(get_products().values_list("id", flat=True))
        openvex_s = openvex_s.filter(Q(product_id__in=product_ids) | Q(product__isnull=True, user=user))

    return openvex_s


def get_openvex_by_document_id(document_id_prefix: str, document_base_id: str) -> Optional[OpenVEX]:
    user = get_current_user()

    if user is None:
        return None

    try:
        openvex = OpenVEX.objects.get(
            document_id_prefix=document_id_prefix,
            document_base_id=document_base_id,
        )
        if not user.is_superuser and openvex not in get_openvex_s():
            return None
        return openvex
    except OpenVEX.DoesNotExist:
        return None


def get_openvex_vulnerabilities() -> QuerySet[OpenVEX_Vulnerability]:
    user = get_current_user()

    if user is None:
        return OpenVEX_Vulnerability.objects.none()

    if user.is_superuser:
        return OpenVEX_Vulnerability.objects.all().order_by("name")

    return OpenVEX_Vulnerability.objects.filter(openvex__in=get_openvex_s()).order_by("name")


def get_openvex_branches() -> QuerySet[OpenVEX_Branch]:
    user = get_current_user()

    if user is None:
        return OpenVEX_Branch.objects.none()

    if user.is_superuser:
        return OpenVEX_Branch.objects.all().order_by("branch__name")

    return OpenVEX_Branch.objects.filter(openvex__in=get_openvex_s()).order_by("branch__name")
