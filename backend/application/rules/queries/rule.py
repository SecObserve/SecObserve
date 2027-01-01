from typing import Optional

from django.db.models.query import QuerySet

from application.access_control.services.current_user import get_current_user
from application.core.queries.product import get_product_ids
from application.rules.models import Rule


def get_general_rules() -> QuerySet[Rule]:
    return Rule.objects.filter(product__isnull=True).order_by("id")


def get_general_rule_by_id(general_rule_id: int) -> Optional[Rule]:
    try:
        return Rule.objects.get(id=general_rule_id, product__isnull=True)
    except Rule.DoesNotExist:
        return None


def get_general_rule_by_id_for_update(general_rule_id: int) -> Optional[Rule]:
    try:
        return Rule.objects.select_for_update().get(id=general_rule_id, product__isnull=True)
    except Rule.DoesNotExist:
        return None


def get_product_rules() -> QuerySet[Rule]:
    user = get_current_user()

    if user is None:
        return Rule.objects.none()

    product_rules = Rule.objects.filter(product__isnull=False).order_by("id")

    if not user.can_access_all_products:
        product_ids = get_product_ids()
        product_rules = product_rules.filter(product_id__in=product_ids)

    return product_rules


def get_product_rule_by_id(product_rule_id: int) -> Optional[Rule]:
    try:
        return Rule.objects.get(id=product_rule_id, product__isnull=False)
    except Rule.DoesNotExist:
        return None


def get_product_rule_by_id_for_update(product_rule_id: int) -> Optional[Rule]:
    try:
        return Rule.objects.select_for_update().get(id=product_rule_id, product__isnull=False)
    except Rule.DoesNotExist:
        return None
