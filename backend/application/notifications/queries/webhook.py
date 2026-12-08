from django.db.models import Q
from django.db.models.query import QuerySet

from application.access_control.services.current_user import get_current_user
from application.authorization.services.authorization import (
    user_has_instance_permission,
)
from application.authorization.services.roles_permissions import Permissions
from application.core.queries.product import get_products
from application.notifications.models import Webhook, Webhook_Delivery


def get_webhooks() -> QuerySet[Webhook]:
    user = get_current_user()

    if user is None:
        return Webhook.objects.none()

    webhooks = Webhook.objects.all().order_by("id")

    if user.is_superuser:
        return webhooks

    # Products and product groups the user is a member of, global webhooks have no product
    webhooks_filter = Q(product__in=get_products())
    if user_has_instance_permission(Permissions.Global_Webhook_View, user):
        webhooks_filter |= Q(product__isnull=True)
    return webhooks.filter(webhooks_filter)


def get_webhook_deliveries() -> QuerySet[Webhook_Delivery]:
    return Webhook_Delivery.objects.filter(webhook__in=get_webhooks()).order_by("-id")
