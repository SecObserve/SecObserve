import os

from application.access_control.models import User
from application.access_control.services.current_user import get_current_user
from application.authorization.services.roles_permissions import Roles
from application.commons.models import Settings
from application.commons.services.functions import get_base_url_frontend
from application.core.models import Product, Product_Invitation
from application.notifications.models import Product_Notification
from application.notifications.services.send_notifications_exception import (
    send_email_notification_background,
)


def send_member_added_notification(user: User, product: Product, role: Roles) -> None:
    """Send an informational email to a user who was added as member of a product or product group.

    Only sent when the user opted in with their default settings, or an administrator switched it on for all users.
    No-op when the user is inactive, has no email address, has email notifications disabled or added themselves.
    Sending happens in a background task, so a failure can never break the membership add.
    """
    if not user.is_active or not user.email or not user.notification_email_active:
        return
    current_user = get_current_user()
    if current_user == user:
        return
    if not Settings.load().member_added_notification_all_users and not _wants_member_added_notification(user):
        return

    role_name = role.name
    product_kind, url = _product_kind_and_url(product)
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


def send_invitation_notification(invitation: Product_Invitation) -> None:
    """Send an invitation email to the email address of a product or product group invitation.

    Used when an invitation is created and when it is resent. Sending happens in a
    background task, so a failure can never break the invitation flow.
    """
    product = invitation.product
    role_name = Roles(invitation.role).name
    product_kind, url = _product_kind_and_url(product)

    current_user = get_current_user()
    invited_by = (
        invitation.invited_by.full_name if invitation.invited_by else (current_user.full_name if current_user else "")
    )
    send_email_notification_background(
        invitation.email,
        f"You are invited to the {product_kind} {product.name}",
        "email/product_invitation.tpl",
        role_name=role_name,
        product_kind=product_kind,
        product_name=product.name,
        invited_by=invited_by,
        url=url,
        expires_at=invitation.expires_at,
        # oidc_reauthentication.oidc_is_configured would create a circular import via oidc_authentication
        oidc_enabled=bool(os.environ.get("OIDC_AUTHORITY")),
    )


def _wants_member_added_notification(user: User) -> bool:
    # Only the default settings count, a user can override a product only after being added to it
    template = Product_Notification.objects.filter(product__isnull=True, user=user).order_by("id").first()
    return template is not None and template.member_added


def _product_kind_and_url(product: Product) -> tuple[str, str]:
    if product.is_product_group:
        return "product group", f"{get_base_url_frontend()}#/product_groups/{product.pk}/show"
    return "product", f"{get_base_url_frontend()}#/products/{product.pk}/show"
