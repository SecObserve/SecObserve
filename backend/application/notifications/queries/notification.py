from typing import Optional

from django.db.models import Q
from django.db.models.query import QuerySet

from application.access_control.services.current_user import get_current_user
from application.core.queries.product import get_products
from application.notifications.models import Notification


def get_notification_by_id(notification_id: int) -> Optional[Notification]:
    try:
        return Notification.objects.get(id=notification_id)
    except Notification.DoesNotExist:
        return None


def get_notifications() -> QuerySet[Notification]:
    user = get_current_user()

    if user is None:
        return Notification.objects.none()

    notifications = Notification.objects.all().order_by("-created")

    if user.can_access_all_products and not user.is_superuser:
        notifications = notifications.filter(product__isnull=False)
    elif not user.is_superuser:
        product_ids = list(get_products().values_list("id", flat=True))
        notifications = notifications.filter(product_id__in=product_ids)

    if not user.is_superuser:
        notifications = notifications.filter(
            Q(type=Notification.TYPE_SECURITY_GATE)
            | Q(type=Notification.TYPE_TASK)
            | Q(type=Notification.TYPE_OBSERVATION)
            | Q(type=Notification.TYPE_OBSERVATION_TITLE)
        )

    return notifications
