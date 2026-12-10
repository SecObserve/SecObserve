from django.db.models import Q
from django.db.models.query import QuerySet

from application.access_control.models import Instance_Permission
from application.access_control.services.current_user import get_current_user


def get_instance_permission_list() -> QuerySet[Instance_Permission]:
    user = get_current_user()
    if user is None:
        return Instance_Permission.objects.none()

    instance_permissions = Instance_Permission.objects.select_related("user", "authorization_group").order_by("id")
    if user.is_superuser:
        return instance_permissions

    if user.is_external:
        # External members don't get the instance permissions of their authorization groups
        return instance_permissions.filter(user=user)

    return instance_permissions.filter(Q(user=user) | Q(authorization_group__users=user))
