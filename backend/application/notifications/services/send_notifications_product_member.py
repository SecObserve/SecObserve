from application.access_control.models import User
from application.access_control.services.current_user import get_current_user
from application.authorization.services.roles_permissions import Roles
from application.commons.models import Settings
from application.commons.services.functions import get_base_url_frontend
from application.core.models import Product
from application.notifications.services.product_notification import (
    get_users_for_product_notification,
)
from application.notifications.services.send_notifications_exception import (
    send_email_notification_background,
)
from application.notifications.types import Product_Notification_Type


def send_member_added_notification(user: User, product: Product, role: Roles) -> None:
    """Send an informational email to a user who was added as member of a product or product group.

    Only sent when the user opted in for the product, or an administrator switched it on for all users.
    No-op when the user is inactive, has no email address or has email notifications disabled.
    Sending happens in a background task, so a failure can never break the membership add.
    """
    if not user.is_active or not user.email or not user.notification_email_active:
        return
    if not Settings.load().member_added_notification_all_users and user not in get_users_for_product_notification(
        product, Product_Notification_Type.MEMBER_ADDED
    ):
        return

    role_name = Roles(role).name
    product_kind, url = _product_kind_and_url(product)

    current_user = get_current_user()
    added_by = current_user.full_name if current_user else ""

    send_email_notification_background(
        user.email,
        f"You were added to the {product_kind} {product.name} as {role_name}",
        "email/product_member.tpl",
        first_name=f" {user.first_name}" if user.first_name else f" {user.full_name}",
        role_name=role_name,
        product_kind=product_kind,
        product_name=product.name,
        added_by=added_by,
        url=url,
    )


def _product_kind_and_url(product: Product) -> tuple[str, str]:
    if product.is_product_group:
        return "product group", f"{get_base_url_frontend()}#/product_groups/{product.pk}/show"
    return "product", f"{get_base_url_frontend()}#/products/{product.pk}/show"
