from typing import Optional

from django.db.models import Exists, OuterRef, Q
from django.db.models.query import QuerySet

from application.access_control.models import Instance_Permission, User
from application.access_control.services.current_user import get_current_user
from application.core.queries.product_member import get_product_members


def get_user_by_id(pk: int) -> Optional[User]:
    try:
        return User.objects.get(pk=pk)
    except User.DoesNotExist:
        return None


def get_user_by_username(username: str) -> Optional[User]:
    try:
        return User.objects.get(username=username)
    except User.DoesNotExist:
        return None


def get_user_by_email(email: str) -> Optional[User]:
    try:
        return User.objects.get(email__iexact=email)
    except User.DoesNotExist:
        return None
    except User.MultipleObjectsReturned:
        return None


def get_users() -> QuerySet[User]:
    user = get_current_user()

    if user is None:
        return User.objects.none()

    users = User.objects.all().order_by("id")

    if user.is_superuser:
        # The UserFilter filters and orders by has_instance_permissions for superusers
        return users.annotate(has_instance_permissions=Exists(Instance_Permission.objects.filter(user=OuterRef("pk"))))

    if not user.is_external:
        return users

    product_members = get_product_members()

    return users.filter(Q(id__in=[member.user_id for member in product_members]) | Q(id=user.pk))


def get_users_without_api_tokens() -> QuerySet[User]:
    user = get_current_user()

    if user is None:
        return User.objects.none()

    users = User.objects.exclude(username__startswith="-product-").order_by("id")

    if user.is_superuser:
        return users.annotate(has_instance_permissions=Exists(Instance_Permission.objects.filter(user=OuterRef("pk"))))

    users = users.filter(is_active=True)

    if not user.is_external:
        return users

    product_members = get_product_members()

    return users.filter(Q(id__in=[member.user_id for member in product_members]) | Q(id=user.pk))
