from datetime import timedelta
from typing import Optional

from django.utils import timezone
from rest_framework.exceptions import ValidationError

from application.access_control.models import User
from application.access_control.queries.user import get_user_by_email
from application.authorization.services.roles_permissions import Roles
from application.commons.models import Settings
from application.core.models import Product, Product_Invitation, Product_Member
from application.core.types import Product_Invitation_Status
from application.notifications.services.send_notifications_product_member import (
    send_member_added_notification,
)

INVITATION_VALIDITY_DAYS = 7


def create_invitation(product: Product, email: str, role: int, invited_by: Optional[User]) -> Product_Invitation:
    """Create an invitation for an email address to become member of a product.

    Only one open (pending) invitation is allowed per product and email address. When a user
    with this email address exists already, the invitation is accepted right away, because
    the user will not log in for the first time anymore.
    """
    email = email.strip().lower()

    # The housekeeping may not have expired them yet, they must not block a new invitation
    Product_Invitation.objects.filter(
        product=product,
        email=email,
        status=Product_Invitation_Status.INVITATION_STATUS_PENDING,
        expires_at__lt=timezone.now(),
    ).update(status=Product_Invitation_Status.INVITATION_STATUS_EXPIRED)

    if Product_Invitation.objects.filter(
        product=product,
        email=email,
        status=Product_Invitation_Status.INVITATION_STATUS_PENDING,
    ).exists():
        raise ValidationError("An open invitation for this email address already exists for this product")

    invitation = Product_Invitation.objects.create(
        product=product,
        email=email,
        role=role,
        invited_by=invited_by,
        expires_at=timezone.now() + timedelta(days=INVITATION_VALIDITY_DAYS),
    )

    user = get_user_by_email(email)
    if user:
        _accept_invitation(invitation, user)

    return invitation


def product_invitation_accept(user: User) -> list[Product_Member]:
    """Accept all open invitations that match the email address of the given user.

    For each matching, non-expired pending invitation the product membership is created if it
    does not exist yet, and the invitation is set to Accepted. New memberships are notified
    and returned; existing memberships keep their role and are not returned, but their
    invitation still becomes Accepted.
    """
    # Invitations created while the feature was enabled must not grant memberships after it has been disabled
    if not Settings.load().feature_email_invitations:
        return []

    email = (user.email or "").strip().lower()
    if not email:
        return []

    created_members: list[Product_Member] = []
    now = timezone.now()
    invitations = Product_Invitation.objects.filter(
        email=email,
        status=Product_Invitation_Status.INVITATION_STATUS_PENDING,
        expires_at__gte=now,
    )

    for invitation in invitations:
        member = _accept_invitation(invitation, user)
        if member:
            created_members.append(member)

    return created_members


def _accept_invitation(invitation: Product_Invitation, user: User) -> Optional[Product_Member]:
    member, created = Product_Member.objects.get_or_create(
        product=invitation.product,
        user=user,
        defaults={"role": invitation.role},
    )
    if created:
        send_member_added_notification(user, invitation.product, Roles(invitation.role))

    invitation.status = Product_Invitation_Status.INVITATION_STATUS_ACCEPTED
    invitation.save()

    return member if created else None


def expire_due_invitations() -> int:
    """Expire all pending invitations whose validity is over and return the number of them."""
    return Product_Invitation.objects.filter(
        status=Product_Invitation_Status.INVITATION_STATUS_PENDING,
        expires_at__lt=timezone.now(),
    ).update(status=Product_Invitation_Status.INVITATION_STATUS_EXPIRED)
