from typing import Optional

from django.db.models.query import QuerySet

from application.access_control.services.current_user import get_current_user
from application.core.models import (
    Branch,
    Product,
    Service,
)
from application.core.queries.product import get_products
from application.scancodeio.models import ScanCodeIO_Project


def get_scancodeio_project(
    product: Product, branch: Optional[Branch], service: Optional[Service]
) -> Optional[ScanCodeIO_Project]:
    try:
        return ScanCodeIO_Project.objects.get(product=product, branch=branch, service=service)
    except ScanCodeIO_Project.DoesNotExist:
        return None


def get_scancodeio_project_by_webhook_token_hash(webhook_token_hash: str) -> Optional[ScanCodeIO_Project]:
    try:
        return ScanCodeIO_Project.objects.get(webhook_token_hash=webhook_token_hash)
    except ScanCodeIO_Project.DoesNotExist:
        return None


def get_scancodeio_projects() -> QuerySet[ScanCodeIO_Project]:
    user = get_current_user()

    if user is None:
        return ScanCodeIO_Project.objects.none()

    scancodeio_projects = ScanCodeIO_Project.objects.select_related("branch", "service").order_by("id")

    if not user.can_access_all_products:
        product_ids = list(get_products().values_list("id", flat=True))
        scancodeio_projects = scancodeio_projects.filter(product_id__in=product_ids)

    return scancodeio_projects


def get_scancodeio_project_by_id(scancodeio_project_id: int) -> Optional[ScanCodeIO_Project]:
    try:
        return ScanCodeIO_Project.objects.select_related("product", "branch", "service").get(pk=scancodeio_project_id)
    except ScanCodeIO_Project.DoesNotExist:
        return None
